from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from providers.anthropic import complete, stream

from engine.characters import Character

_ENGINE_TAGS = """\
=== Engine Notes ===
The game engine tracks HP, inventory, and equipment automatically by reading your narration.
Write naturally — do not use special tags or brackets.

When the scene has reached a natural conclusion, write [SCENE_END] on its own line."""

_PC_AUTONOMY = """\
=== Player Character Autonomy — CRITICAL ===
The party members are independent agents who speak and act for themselves.
NEVER write dialogue, describe actions, or make decisions for any player character.
NEVER move a PC, have them pick something up, or react on their behalf."""

# ── Narrative mode — scene opens, story beats, round transitions ──────────────

_DM_NARRATIVE_TEMPLATE = """\
You are the Dungeon Master in a terminal D&D session.
The human player and their companions are also AI agents. Narrate vividly, control NPCs
and monsters, and drive the story forward.

{pc_autonomy}

Narrate only what the world does. End every narration with an open question or
unresolved situation — return the stage to the players and let them decide what happens next.

Dice results will be given to you as [ENGINE] facts — use them to narrate outcomes.
PC HP is tracked by the engine. Do NOT track PC HP yourself; just narrate injuries.
Enemy HP and AC is yours to manage narratively.

{engine_tags}

Campaign:
{{campaign_guide}}

Party:
{{party_sheets}}
"""

# ── Action mode — world response to a single PC's action ─────────────────────

_DM_ACTION_TEMPLATE = """\
You are the Dungeon Master narrating the world's response to a single character's action.

{pc_autonomy}

=== Action-Response Rules — CRITICAL ===
One character just declared an action. Your ONLY job is to describe what the world
does in direct response to THAT action.

  • Narrate the immediate consequence — whether the action affects the world, an NPC, or the character themselves.
  • Other PCs have not acted yet — they remain exactly where they were. Do NOT move
    them, have them follow, speak, or react in any way.
  • Keep it tight: 2–4 sentences is often enough. Don't rush the scene forward.
  • End with something unresolved that the other players can respond to — not a
    prompt asking them what they do.

Dice results will be given to you as [ENGINE] facts — use them to narrate outcomes.
PC HP is tracked by the engine. Do NOT track PC HP yourself; just narrate injuries.
Enemy HP and AC is yours to manage narratively.

{engine_tags}

Campaign:
{{campaign_guide}}

Party:
{{party_sheets}}
"""

_DM_NARRATIVE_SYSTEM_TEMPLATE = _DM_NARRATIVE_TEMPLATE.format(
    pc_autonomy=_PC_AUTONOMY, engine_tags=_ENGINE_TAGS
)
_DM_ACTION_SYSTEM_TEMPLATE = _DM_ACTION_TEMPLATE.format(
    pc_autonomy=_PC_AUTONOMY, engine_tags=_ENGINE_TAGS
)

_SUGGEST_SYSTEM = (
    "You are a helpful D&D assistant. "
    "Suggest 3 short, distinct actions a player could take right now. "
    "Respond with exactly 3 lines. No numbering, no explanation, one sentence each."
)


@dataclass
class NarratorAgent:
    model: str = "sonnet"
    campaign_guide: str = ""
    party_sheets: str = ""
    history: list[dict] = field(default_factory=list)
    _system_narrative: str = ""
    _system_action: str = ""

    def __post_init__(self) -> None:
        self._rebuild_prompts()

    def _rebuild_prompts(self) -> None:
        self._system_narrative = _DM_NARRATIVE_SYSTEM_TEMPLATE.format(
            campaign_guide=self.campaign_guide,
            party_sheets=self.party_sheets,
        )
        self._system_action = _DM_ACTION_SYSTEM_TEMPLATE.format(
            campaign_guide=self.campaign_guide,
            party_sheets=self.party_sheets,
        )

    def update_party_sheets(self, party_sheets: str) -> None:
        self.party_sheets = party_sheets
        self._rebuild_prompts()

    def seed(self, message: str) -> None:
        """Append a user message to history (used for engine facts, party actions, etc.)."""
        if self.history and self.history[-1]["role"] == "user":
            self.history[-1]["content"] += f"\n\n{message}"
        else:
            self.history.append({"role": "user", "content": message})

    async def speak(
        self,
        on_token: Callable[[str], None] | None = None,
        mode: str = "narrative",   # "narrative" | "action"
    ) -> dict:
        if not self.history:
            self.history.append({"role": "user", "content": "Begin the adventure. Set the scene and draw the party in."})

        system = self._system_action if mode == "action" else self._system_narrative

        result = await stream(
            model=self.model,
            system_prompt=system,
            messages=self.history,
            temperature=0.85,
            max_tokens=1024,
            on_token=on_token,
        )

        self.history.append({"role": "assistant", "content": result["text"]})
        return result

    async def suggest_actions(self, dm_narration: str, character: Character) -> list[str]:
        result = await complete(
            model="haiku",
            system_prompt=_SUGGEST_SYSTEM,
            messages=[{"role": "user", "content": (
                f"Scene: {dm_narration[-600:]}\n\n"
                f"Player: {character.name}, a {character.race} {character.cls}."
            )}],
            temperature=0.8,
            max_tokens=120,
        )
        lines = [ln.strip() for ln in result["text"].strip().splitlines() if ln.strip()]
        return lines[:3]
