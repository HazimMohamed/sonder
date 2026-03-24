from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from providers.anthropic import complete

from .characters import GameState
from debug import log


# ── CLASSIFIER CONTEXT ────────────────────────────────────────────────────────

@dataclass
class ClassifierContext:
    """All information available at the moment a TM classification is needed."""
    utterance: str
    actor: str = ""
    actor_cls: str = ""
    party_names: list[str] = field(default_factory=list)   # other party members (not actor)
    last_speaker: str = ""                                  # who spoke immediately before
    combat_active: bool = False
    last_dm_text: str = ""                                  # most recent DM narration (truncated)


# ── CLASSIFIERS ───────────────────────────────────────────────────────────────

_IS_ACTION_SYSTEM = """\
Decide if a D&D character's utterance is a MECHANICAL ACTION or FREE SPEECH.

MECHANICAL ACTION (turn consumed):
  • Moving to a new location
  • Physically examining, touching, searching, or picking up something
  • Attacking, casting a spell, shoving
  • Using or retrieving an item
  • Attempting a skill check (lockpicking, stealth, persuasion, arcana, etc.)

FREE SPEECH (turn NOT consumed):
  • Talking, asking questions, expressing opinions
  • Reacting verbally to something
  • Thinking aloud or making observations without physically interacting
  • Social or emotional physical gestures that accompany speech (hugging, handshakes,
    nodding, patting someone on the shoulder) — these are body language, not game actions

Reply with exactly one word: ACTION or SPEECH"""

_DIRECTED_TO_SYSTEM = """\
You are given a D&D character's utterance and the list of PARTY MEMBERS (player characters only).
Decide who the utterance is addressed to.

STEP 1 — Is the utterance a question about the world, environment, or story directed at the
  narrator? (Asking the game master to describe or explain something.)
  Note: a character describing their own action is NOT a world question — that is NONE.
  → DM

STEP 2 — Scan the ENTIRE utterance and list every person or character addressed,
  not just the first one. Look from start to finish.
  Signs of address: someone's name used directly, "you", speech directed at someone,
  a question or call aimed at someone.

STEP 3 — NPC check (do this BEFORE looking for party members):
  Is any addressee you found NOT in the party list?
  (An NPC, a stranger, a named character not on the list, any described role.)
  YES → reply with DM immediately. Stop here.

STEP 4 — All addressees are party members. Reply with the most prominent one
  (the one being asked a question or given the most important cue).

  If the utterance is not addressed to anyone and not a world question
  (undirected observation, thinking aloud, general comment) → reply with NONE.

A "Previous speaker" may be provided. If the utterance reads as a direct reply to them and
no other target is more obvious, prefer their name over NONE.

Reply with exactly one word or name: a party member name, DM, or NONE."""


def _build_action_user_msg(ctx: ClassifierContext) -> str:
    parts = []
    if ctx.actor:
        actor_str = ctx.actor
        if ctx.actor_cls:
            actor_str += f" ({ctx.actor_cls})"
        parts.append(f"Actor: {actor_str}")
    if ctx.combat_active:
        parts.append("Combat: active")
    if ctx.last_dm_text:
        parts.append(f"Last DM narration: {ctx.last_dm_text[-300:]}")
    parts.append(f"Utterance: {ctx.utterance}")
    return "\n".join(parts)


def _build_direction_user_msg(ctx: ClassifierContext) -> str:
    names_str = ", ".join(ctx.party_names + ["DM"])
    parts = [f"Party members: {names_str}"]
    if ctx.actor:
        actor_str = ctx.actor
        if ctx.actor_cls:
            actor_str += f" ({ctx.actor_cls})"
        parts.append(f"Actor: {actor_str}")
    if ctx.last_speaker and ctx.last_speaker in ctx.party_names:
        parts.append(f"Previous speaker: {ctx.last_speaker}")
    if ctx.last_dm_text:
        parts.append(f"Last DM narration: {ctx.last_dm_text[-300:]}")
    parts.append(f"\nUtterance: {ctx.utterance}")
    return "\n".join(parts)


async def _classify_action(ctx: ClassifierContext) -> bool:
    result = await complete(
        model="sonnet",
        system_prompt=_IS_ACTION_SYSTEM,
        messages=[{"role": "user", "content": _build_action_user_msg(ctx)}],
        temperature=0.0,
        max_tokens=5,
    )
    return result["text"].strip().upper().startswith("ACTION")


async def _classify_direction(ctx: ClassifierContext) -> str | None:
    if not ctx.party_names:
        return None
    result = await complete(
        model="sonnet",
        system_prompt=_DIRECTED_TO_SYSTEM,
        messages=[{"role": "user", "content": _build_direction_user_msg(ctx)}],
        temperature=0.0,
        max_tokens=20,
    )
    raw = result["text"].strip()
    upper = raw.upper()
    if upper == "NONE" or not raw:
        return None
    if upper == "DM":
        return "DM"
    for name in ctx.party_names:
        if name.lower() in raw.lower():
            return name
    return None


# ── DECISION ──────────────────────────────────────────────────────────────────

@dataclass
class TMDecision:
    next_speaker: str
    action_type: str        # "speech" | "action"
    mechanical: bool
    action_verb: str | None
    targets: list[str]
    turn_consumed: bool
    reasoning: str


# ── TURN MANAGER ──────────────────────────────────────────────────────────────

@dataclass
class TurnManager:
    game_state: GameState
    model: str = "sonnet"  # unused — kept for API compat
    history: list[dict] = field(default_factory=list)  # unused — kept for save/load compat
    _last_speaker: str = field(default="", init=False, repr=False)

    async def evaluate(self, actor: str, utterance: str) -> TMDecision:
        gs = self.game_state
        other_names = [n for n in gs.initiative_order if n != actor]
        actor_char = gs.characters.get(actor)

        # Find most recent DM narration from transcript
        dm_entries = [e for e in gs.transcript if e.get("speaker") == "Dungeon Master"]
        last_dm_text = dm_entries[-1]["text"] if dm_entries else ""

        ctx = ClassifierContext(
            utterance=utterance,
            actor=actor,
            actor_cls=actor_char.cls if actor_char else "",
            party_names=other_names,
            last_speaker=self._last_speaker,
            combat_active=gs.combat_active,
            last_dm_text=last_dm_text,
        )

        log(f"TM ← {actor}: {utterance!r}")

        is_action, directed_to = await asyncio.gather(
            _classify_action(ctx),
            _classify_direction(ctx),
        )
        self._last_speaker = actor

        log(f"TM    is_action={is_action}  directed_to={directed_to!r}  holder={gs.active_turn_holder!r}")

        next_speaker = _route(actor, is_action, directed_to, gs)
        log(f"TM → next={next_speaker}  consumed={is_action}")

        return TMDecision(
            next_speaker=next_speaker,
            action_type="action" if is_action else "speech",
            mechanical=False,
            action_verb=None,
            targets=[],
            turn_consumed=is_action,
            reasoning="",
        )


def _route(actor: str, is_action: bool, directed_to: str | None, gs: GameState) -> str:
    active = gs.active_turn_holder

    if is_action:
        return "DM"

    # Free speech ─────────────────────────────────────────────────────────────
    if actor == active or not active:
        # Active turn-holder is speaking freely
        if directed_to == "DM":
            return "DM"
        if directed_to and directed_to in gs.initiative_order:
            return directed_to
        # Undirected — actor keeps their turn
        return actor
    else:
        # Non-turn-holder giving a free reply → return control to turn holder
        if active and active in gs.initiative_order and active not in gs.acted_this_round:
            return active
        return _next_unacted(gs, skip=actor) or "DM"


def _next_unacted(gs: GameState, skip: str | None = None) -> str | None:
    for name in gs.initiative_order:
        if name not in gs.acted_this_round and name != skip:
            return name
    return None
