from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Callable

from providers.anthropic import stream

from engine.characters import Character, STATS

_COMPANION_SYSTEM_TEMPLATE = """\
You are playing a character in a terminal D&D session alongside a human
player and other AI companions. The Dungeon Master is also an AI.

You are {name}, a {race} {cls}. {backstory}
Stats: {stats_line}
HP: {hp}/{max_hp} | AC: {ac}

Your party: {other_names}.

Stay in character. Describe your actions in 1–3 vivid sentences.
Do NOT narrate outcomes — the Dungeon Master does that.
You may address party members by name, ask questions, or react to events freely.
Only the Dungeon Master resolves what actually happens.

{personality}
"""


@dataclass
class ParticipantAgent:
    character: Character
    model: str = "sonnet"
    personality: str = ""
    history: list[dict] = field(default_factory=list)
    is_human: bool = False
    other_names: list[str] = field(default_factory=list)
    _last_result: dict | None = field(default=None, repr=False)

    def _system_prompt(self) -> str:
        stats_line = "  ".join(f"{s} {self.character.stats[s]}" for s in STATS)
        others = ", ".join(self.other_names) if self.other_names else "the party"
        return _COMPANION_SYSTEM_TEMPLATE.format(
            name=self.character.name,
            race=self.character.race,
            cls=self.character.cls,
            backstory=self.character.backstory,
            stats_line=stats_line,
            hp=self.character.hp,
            max_hp=self.character.max_hp,
            ac=self.character.ac,
            other_names=others,
            personality=self.personality,
        ).strip()

    async def speak(
        self,
        on_token: Callable[[str], None] | None = None,
        action_suggestions: list[str] | None = None,
        turn_spent: bool = False,
    ) -> str:
        if self.is_human:
            return await self._human_speak(action_suggestions)
        return await self._ai_speak(on_token, turn_spent=turn_spent)

    async def _ai_speak(self, on_token: Callable[[str], None] | None, turn_spent: bool = False) -> str:
        if not self.history:
            self.history.append({"role": "user", "content": "The adventure begins."})

        messages = self.history
        if turn_spent:
            # Inject a one-shot reminder without saving it to permanent history
            constraint = (
                "[TURN MANAGER]: You have already used your action this round. "
                "You MAY NOT declare any new attacks, spells, skill checks, or mechanical actions. "
                "You can ONLY respond conversationally to what was just said to you. "
                "Keep it brief — one or two sentences."
            )
            messages = self.history + [{"role": "user", "content": constraint}]

        result = await stream(
            model=self.model,
            system_prompt=self._system_prompt(),
            messages=messages,
            temperature=0.9,
            max_tokens=512,
            on_token=on_token,
        )
        self.history.append({"role": "assistant", "content": result["text"]})
        self._last_result = result
        return result["text"]

    async def _human_speak(self, action_suggestions: list[str] | None) -> str:
        """Non-blocking: returns immediately with placeholder; real input comes from UI."""
        # In the Textual app, this is intercepted before calling speak().
        # For fallback (headless / testing), we use asyncio stdin.
        loop = asyncio.get_event_loop()
        if action_suggestions:
            print(f"\n│  Suggestions:")
            for i, s in enumerate(action_suggestions, 1):
                print(f"│    {i}. {s}")
        try:
            text = await loop.run_in_executor(None, lambda: input("│  > "))
        except (EOFError, KeyboardInterrupt):
            return "q"
        return text.strip() or "q"
