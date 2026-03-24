from __future__ import annotations

import asyncio
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

_DEV_CHEAT_INITIATIVE = os.getenv("DEV_CHEAT_INITIATIVE", "").lower() in ("1", "true", "yes")


from .characters import (
    Character, ActionResult, GameState,
    ITEM_REGISTRY, pick_up, equip, unequip, drop, give, use_consumable,
    resolve_attack, roll_initiative, recalculate_ac,
)
from .turn_manager import TurnManager, TMDecision
from .action_classifier import classify_dm_actions
from debug import log, log_separator

_SCENE_END_RE = re.compile(r"\[SCENE_END\]")


async def _apply_classified_actions(
    dm_text: str,
    game_state: GameState,
    on_state_update: Callable[[GameState], None],
    on_action_result: Callable[["ActionResult"], None],
) -> None:
    """Run action classifier on DM narration and apply any mechanical effects found."""
    pc_names = list(game_state.characters.keys())
    item_names = list(ITEM_REGISTRY.keys())
    actions = await classify_dm_actions(dm_text, pc_names, item_names)

    for act in actions:
        atype = act.get("type")
        try:
            if atype == "damage":
                char = game_state.characters.get(act["target"])
                if char:
                    amount = int(act["amount"])
                    old_hp = char.hp
                    char.hp = max(0, char.hp - amount)
                    log(f"ACLF  damage {char.name}: {old_hp} → {char.hp} (-{amount})")
                    on_action_result(ActionResult(
                        actor="Enemy", target=char.name,
                        roll=0, total=0, hit=True, damage=amount,
                        description=f"{char.name} takes {amount} damage ({char.hp}/{char.max_hp} HP remaining).",
                    ))
                    on_state_update(game_state)

            elif atype == "heal":
                char = game_state.characters.get(act["target"])
                if char:
                    amount = int(act["amount"])
                    old_hp = char.hp
                    char.hp = min(char.max_hp, char.hp + amount)
                    log(f"ACLF  heal {char.name}: {old_hp} → {char.hp} (+{char.hp - old_hp})")
                    on_state_update(game_state)

            elif atype == "pickup":
                char = game_state.characters.get(act["character"])
                if char:
                    item_name = act["item"]
                    item = ITEM_REGISTRY.get(item_name)
                    if item is None:
                        # Unknown item — create a misc placeholder
                        from .characters import Item
                        item = Item(name=item_name, kind="misc")
                    pick_up(char, item)
                    log(f"ACLF  pickup {char.name} ← {item.name}")
                    on_state_update(game_state)

            elif atype == "equip":
                char = game_state.characters.get(act["character"])
                if char:
                    equip(char, act["item"])
                    log(f"ACLF  equip {char.name} ← {act['item']}")
                    on_state_update(game_state)

            elif atype == "unequip":
                char = game_state.characters.get(act["character"])
                if char:
                    unequip(char, act["slot"])
                    log(f"ACLF  unequip {char.name} slot={act['slot']}")
                    on_state_update(game_state)

            elif atype == "drop":
                char = game_state.characters.get(act["character"])
                if char:
                    drop(char, act["item"])
                    log(f"ACLF  drop {char.name} → {act['item']}")
                    on_state_update(game_state)

            elif atype == "give":
                giver = game_state.characters.get(act["from"])
                receiver = game_state.characters.get(act["to"])
                if giver and receiver:
                    give(giver, receiver, act["item"])
                    log(f"ACLF  give {giver.name} → {receiver.name}: {act['item']}")
                    on_state_update(game_state)

            elif atype == "use":
                char = game_state.characters.get(act["character"])
                if char:
                    effect = use_consumable(char, act["item"])
                    if effect:
                        log(f"ACLF  use {char.name}: {effect}")
                        on_state_update(game_state)

        except (KeyError, ValueError, TypeError) as e:
            log(f"ACLF  skipping malformed action {act}: {e}", level="warning")


# ── SAVE / LOAD ───────────────────────────────────────────────────────────────

def _write_save(path: str, game_state: GameState, narrator_history: list[dict],
                participant_histories: dict[str, list[dict]],
                tm_history: list[dict], companion_configs: list[dict]) -> None:
    data = {
        "version": 2,
        "scene": game_state.scene,
        "total_cost": game_state.total_cost,
        "tutorial_seen": game_state.tutorial_seen,
        "characters": {name: char.to_dict() for name, char in game_state.characters.items()},
        "companion_configs": companion_configs,
        "narrator_history": narrator_history,
        "participant_histories": participant_histories,
        "tm_history": tm_history,
        "initiative_order": game_state.initiative_order,
        "transcript": game_state.transcript,
    }
    Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")


def load_save(path: str) -> dict | None:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return None


# ── SESSION ───────────────────────────────────────────────────────────────────

@dataclass
class Session:
    narrator: "NarratorAgent"       # type: ignore[name-defined]  # avoid circular import
    participants: list              # list[ParticipantAgent]
    tm: TurnManager
    game_state: GameState
    save_path: str | None = None
    _companion_configs: list[dict] = field(default_factory=list)

    async def run(
        self,
        on_speak_start: Callable[[str, str], None],
        on_token: Callable[[str], None],
        on_speak_end: Callable[[str, dict], None],
        on_state_update: Callable[[GameState], None],
        on_action_result: Callable[[ActionResult], None],
        on_human_input: Callable[[list[str]], "asyncio.Future[str]"] | None = None,
        on_tm_note: Callable[[str], None] | None = None,
    ) -> None:
        human = next((p for p in self.participants if p.is_human), None)
        gs = self.game_state

        log_separator("SESSION START")
        log(f"      participants: {[p.character.name for p in self.participants]}")
        log(f"      human: {human.character.name if human else 'none'}")
        log(f"      starting scene: {gs.scene}")

        def _get_participant(name: str):
            return next((p for p in self.participants if p.character.name == name), None)

        # Build participant_histories dict
        participant_histories: dict[str, list[dict]] = {
            p.character.name: p.history for p in self.participants
        }

        game_over = False

        # ── Roll initiative once for the entire session ───────────────────────────
        if not gs.initiative_order:
            initiative_rolls: list[tuple[str, int]] = []
            for p in self.participants:
                if _DEV_CHEAT_INITIATIVE and p.is_human:
                    total, raw = 99, 99
                    log(f"INIT  {p.character.name}: {total} (DEV cheat)")
                else:
                    total, raw = roll_initiative(p.character)
                    log(f"INIT  {p.character.name}: {total} (raw {raw})")
                initiative_rolls.append((p.character.name, total))
            initiative_rolls.sort(key=lambda x: x[1], reverse=True)
            gs.initiative_order = [name for name, _ in initiative_rolls]
            log(f"INIT  fixed order for session: {gs.initiative_order}")
            on_state_update(gs)

        while not game_over:
            gs.scene_backdrop_given = False
            gs.acted_this_round = set()

            log_separator(f"SCENE {gs.scene} START")

            # ── DM opens the scene ────────────────────────────────────────────
            log("TURN  Dungeon Master  [scene open]")
            colour = "green"
            gs.current_speaker = "Dungeon Master"
            on_speak_start("Dungeon Master", colour)
            dm_result = await self.narrator.speak(on_token=on_token)
            on_speak_end("Dungeon Master", dm_result)
            gs.total_cost += dm_result["cost_usd"]
            log(f"      DM spoke  {dm_result['latency_ms']:.0f}ms  ${dm_result['cost_usd']:.5f}")

            dm_text = dm_result["text"]
            await _apply_classified_actions(dm_text, gs, on_state_update, on_action_result)

            gs.transcript.append({"speaker": "Dungeon Master", "text": dm_text, "scene": gs.scene})
            gs.scene_backdrop_given = True

            # Seed all participant histories with DM narration
            for p in self.participants:
                _update_participant_history(p.history, "Dungeon Master", p.character.name, dm_text)

            if _SCENE_END_RE.search(dm_text):
                log(f"      [SCENE_END] in opening narration — advancing to scene {gs.scene + 1}")
                gs.scene += 1
                self._save(gs, participant_histories)
                continue

            # ── Turn loop ─────────────────────────────────────────────────────
            current_speaker = gs.initiative_order[0] if gs.initiative_order else "DM"
            _speech_streak = 0  # guard against infinite speech loops
            _max_speech_streak = max(8, len(self.participants) * 3)
            _dm_mode = "narrative"  # flips to "action" when a turn-consuming action routes to DM

            while True:
                # Hard-coded bypass: any HP just hit 0 → DM
                downed = [n for n, c in gs.characters.items() if c.hp <= 0]
                if downed:
                    log(f"      HP=0 bypass: {downed} → forcing DM")
                    current_speaker = "DM"
                    _dm_mode = "action"

                if current_speaker == "SCENE_END":
                    log("TURN  SCENE_END reached — breaking turn loop")
                    break

                if current_speaker == "DM":
                    log(f"TURN  Dungeon Master  [round {gs.round}]  mode={_dm_mode}  acted={list(gs.acted_this_round)}")
                    gs.current_speaker = "Dungeon Master"
                    on_speak_start("Dungeon Master", "green")
                    dm_result = await self.narrator.speak(on_token=on_token, mode=_dm_mode)
                    _dm_mode = "narrative"  # reset after each DM turn
                    on_speak_end("Dungeon Master", dm_result)
                    gs.total_cost += dm_result["cost_usd"]
                    log(f"      DM spoke  {dm_result['latency_ms']:.0f}ms  ${dm_result['cost_usd']:.5f}")
                    dm_text = dm_result["text"]
                    await _apply_classified_actions(dm_text, gs, on_state_update, on_action_result)
                    gs.transcript.append({"speaker": "Dungeon Master", "text": dm_text, "scene": gs.scene})
                    for p in self.participants:
                        _update_participant_history(p.history, "Dungeon Master", p.character.name, dm_text)
                    if _SCENE_END_RE.search(dm_text):
                        log("      [SCENE_END] in DM narration — breaking turn loop")
                        break
                    _speech_streak = 0
                    # If all participants have acted, reset for the next round
                    all_acted_now = all(p.character.name in gs.acted_this_round for p in self.participants)
                    if all_acted_now:
                        log(f"      all acted after DM — resetting round → {gs.round + 1}")
                        gs.acted_this_round = set()
                        gs.round += 1
                        on_state_update(gs)
                        next_after_dm = gs.initiative_order[0] if gs.initiative_order else "DM"
                    else:
                        holder = gs.active_turn_holder
                        if holder and holder not in gs.acted_this_round and _get_participant(holder) is not None:
                            next_after_dm = holder
                        else:
                            next_after_dm = _next_speaker(gs)
                    log(f"      next speaker after DM: {next_after_dm}  acted={list(gs.acted_this_round)}")
                    current_speaker = next_after_dm
                    continue

                participant = _get_participant(current_speaker)
                if participant is None:
                    log(f"      participant {current_speaker!r} not found — skipping", level="warning")
                    current_speaker = _next_speaker(gs)
                    continue

                char = participant.character

                # ── AI or Human speaks ────────────────────────────────────────
                turn_cost = 0.0
                role = "HUMAN" if participant.is_human else "AI"
                log(f"TURN  {char.name}  [{role}]  round={gs.round}  streak={_speech_streak}")
                # Update active_turn_holder only if this isn't a free reply from a non-holder
                prev_holder = gs.active_turn_holder
                is_free_reply = (
                    prev_holder
                    and prev_holder != char.name
                    and prev_holder not in gs.acted_this_round
                )
                if not is_free_reply:
                    gs.active_turn_holder = char.name
                    log(f"      active_turn_holder → {char.name}")
                gs.current_speaker = char.name
                on_state_update(gs)
                if participant.is_human:
                    already_acted_human = char.name in gs.acted_this_round
                    if already_acted_human:
                        suggestions = []
                        log(f"      {char.name} already acted — skipping action suggestions (free reply only)")
                    else:
                        suggestions = await self.narrator.suggest_actions(dm_text, char)
                        log(f"      suggestions: {suggestions}")
                    if on_human_input:
                        utterance = await on_human_input(suggestions)
                        # Stream human utterance through transcript
                        on_speak_start(char.name, "yellow")
                        for c in utterance:
                            on_token(c)
                        on_speak_end(char.name, {"text": utterance, "cost_usd": 0.0, "latency_ms": 0.0})
                    else:
                        on_speak_start(char.name, "yellow")
                        utterance = await participant.speak(action_suggestions=suggestions)
                        on_speak_end(char.name, {"text": utterance, "cost_usd": 0.0, "latency_ms": 0.0})
                    log(f"      {char.name} said: {utterance!r}")
                else:
                    already_acted = char.name in gs.acted_this_round
                    if already_acted:
                        log(f"      {char.name} has already acted — injecting turn_spent constraint")
                    on_speak_start(char.name, "cyan")
                    utterance = await participant.speak(on_token=on_token, turn_spent=already_acted)
                    speak_result = participant._last_result or {"text": utterance, "cost_usd": 0.0, "latency_ms": 0.0}
                    on_speak_end(char.name, speak_result)
                    turn_cost = speak_result.get("cost_usd", 0.0)
                    log(f"      {char.name} said: {utterance!r}")
                    log(f"      {speak_result['latency_ms']:.0f}ms  ${turn_cost:.5f}")
                gs.current_speaker = ""
                gs.total_cost += turn_cost
                gs.transcript.append({"speaker": char.name, "text": utterance, "scene": gs.scene})

                # Feed to all participants (including speaker — they get role: "assistant")
                for p in self.participants:
                    _update_participant_history(p.history, char.name, p.character.name, utterance)
                # Feed to narrator with turn-scope context
                self.narrator.seed(f"[{char.name}]: {utterance}")
                others_waiting = [
                    n for n in gs.initiative_order
                    if n not in gs.acted_this_round and n != char.name
                ]
                if others_waiting:
                    waiting_str = ", ".join(others_waiting)
                    self.narrator.seed(
                        f"[ENGINE: {waiting_str} "
                        f"{'has' if len(others_waiting) == 1 else 'have'} not yet acted. "
                        f"If you narrate next, respond only to {char.name}'s action — "
                        f"do not move or speak for anyone else.]"
                    )

                # Debug snapshot (dev mode only) — captures state before TM routing decision
                label = f"s{gs.scene}r{gs.round}_{char.name.replace(' ', '_')}"
                self._save(gs, participant_histories, label=label)

                # ── TM evaluates ──────────────────────────────────────────────
                decision = await self.tm.evaluate(char.name, utterance)

                # Already-acted characters cannot consume another turn this round
                if char.name in gs.acted_this_round and decision.turn_consumed:
                    log(f"      {char.name} already acted — overriding action to free speech")
                    decision.turn_consumed = False
                    decision.mechanical = False
                    # If TM would have sent us to DM, keep the floor with the active holder instead
                    if decision.next_speaker == "DM":
                        holder = gs.active_turn_holder
                        decision.next_speaker = holder if holder else _next_speaker(gs)

                if on_tm_note:
                    on_tm_note(_format_tm_note(char.name, decision))

                if decision.mechanical:
                    # Resolve dice for player-vs-character targets
                    for target_name in decision.targets:
                        target_char = gs.characters.get(target_name)
                        if target_char and decision.action_verb == "attack":
                            action_result = resolve_attack(char, target_char)
                            log(f"DICE  {action_result.description}")
                            on_action_result(action_result)
                            on_state_update(gs)
                            self.narrator.seed(f"[ENGINE]: {action_result.description}")

                if decision.turn_consumed:
                    gs.acted_this_round.add(char.name)
                    gs.active_turn_holder = ""  # drop ▶ immediately, before DM starts
                    on_state_update(gs)
                    log(f"      turn consumed — acted_this_round: {list(gs.acted_this_round)}")
                    _dm_mode = "action"  # DM will respond in action mode

                _speech_streak = 0 if decision.turn_consumed else _speech_streak + 1

                # TM says who goes next
                next_sp = decision.next_speaker
                if next_sp == "SCENE_END":
                    current_speaker = "SCENE_END"
                elif next_sp == "DM":
                    current_speaker = "DM"
                elif _get_participant(next_sp) is not None:
                    current_speaker = next_sp
                else:
                    log(f"      TM suggested {next_sp!r} but not found — falling back to _next_speaker", level="warning")
                    current_speaker = _next_speaker(gs)

                log(f"      current_speaker → {current_speaker}")

                # Guard against infinite speech loops
                if _speech_streak >= _max_speech_streak:
                    log(f"      speech streak {_speech_streak} hit max {_max_speech_streak} — forcing _next_speaker", level="warning")
                    current_speaker = _next_speaker(gs)
                    _speech_streak = 0

                # If everyone has acted, go back to DM for scene continuation
                all_acted = all(p.character.name in gs.acted_this_round for p in self.participants)
                if all_acted and current_speaker not in ("DM", "SCENE_END"):
                    log(f"      all acted — forcing DM, resetting round → {gs.round + 1}")
                    current_speaker = "DM"
                    _dm_mode = "narrative"  # round transition is a story beat
                    gs.acted_this_round = set()
                    gs.round += 1

            # ── Scene end ─────────────────────────────────────────────────────
            log(f"SCENE {gs.scene} END — advancing to scene {gs.scene + 1}")
            gs.scene += 1
            gs.round = 1
            self._save(gs, participant_histories)
            log(f"      saved to {self.save_path}")

    def _save(self, gs: GameState, participant_histories: dict[str, list[dict]],
              label: str | None = None) -> None:
        if not self.save_path:
            return
        _write_save(
            self.save_path, gs, self.narrator.history,
            participant_histories, self.tm.history, self._companion_configs,
        )
        if _DEV_CHEAT_INITIATIVE and label:
            # Granular debug snapshot alongside the main save
            debug_path = Path(self.save_path).with_suffix(f".debug_{label}.json")
            _write_save(
                str(debug_path), gs, self.narrator.history,
                participant_histories, self.tm.history, self._companion_configs,
            )
            log(f"      debug snapshot → {debug_path.name}")


def _format_tm_note(actor: str, decision: "TMDecision") -> str:
    ns = decision.next_speaker
    if decision.turn_consumed:
        return f"{actor} ends their turn"
    if ns == actor:
        return f"Undirected — {actor} keeps the floor"
    if ns == "DM":
        return f"Free speech → DM"
    return f"Free speech → {ns}"


def _next_speaker(gs: GameState) -> str:
    """Pick the next participant who hasn't acted this round."""
    for name in gs.initiative_order:
        if name not in gs.acted_this_round:
            return name
    return "DM"


def _update_participant_history(history: list[dict], speaker: str, agent_name: str, content: str) -> None:
    """Strict user/assistant alternation for a participant's history."""
    if speaker == agent_name:
        history.append({"role": "assistant", "content": content})
    else:
        formatted = f"[{speaker}]: {content}"
        if history and history[-1]["role"] == "user":
            history[-1]["content"] += f"\n\n{formatted}"
        else:
            history.append({"role": "user", "content": formatted})
