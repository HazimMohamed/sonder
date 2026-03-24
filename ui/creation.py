from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass

from textual import work
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Footer, Input, OptionList, RichLog, Static
from textual.widgets.option_list import Option

from providers.anthropic import complete

from engine.characters import (
    Character, RACES, CLASSES, STATS,
    _BASE_HP, assign_starting_gear,
)

CSS = """
CharacterCreationScreen {
    align: center top;
    padding: 2 4;
}
#log {
    border: round $primary-darken-2;
    padding: 0 2;
    height: 1fr;
    width: 70;
}
#prompt {
    width: 70;
    color: $text;
    margin: 1 0 0 0;
    text-style: bold;
}
#picker {
    border: round $accent;
    width: 70;
    height: auto;
    max-height: 12;
    margin-top: 0;
    display: none;
}
#picker.active { display: block; }
#name-input {
    width: 70;
    margin-top: 0;
    display: none;
}
#name-input.active { display: block; }
"""


async def _generate_backstory(name: str, race: str, cls: str, stats: dict) -> str:
    top = sorted(stats.items(), key=lambda x: x[1], reverse=True)[:2]
    top_str = ", ".join(f"{s} {v}" for s, v in top)
    result = await complete(
        model="haiku",
        system_prompt="Write a 2-sentence backstory for a D&D character. Be evocative and specific. No clichés.",
        messages=[{"role": "user", "content": f"{name}, a {race} {cls}. Strongest stats: {top_str}."}],
        temperature=0.9,
        max_tokens=80,
    )
    return result["text"].strip()


def _roll_4d6_drop_lowest() -> tuple[int, list[int]]:
    dice = [random.randint(1, 6) for _ in range(4)]
    return sum(sorted(dice)[1:]), dice


class CharacterCreationScreen(Screen):
    CSS = CSS
    BINDINGS = [
        Binding("escape", "back", "Back", show=True),
        Binding("ctrl+r", "random_character", "Random (dev)", show=True),
    ]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._rolled: list[int] = []
        self._remaining: list[tuple[int, int]] = []  # (roll_idx, value)
        self._stats: dict[str, int] = {}
        self._stat_idx: int = 0
        self._race: str = ""
        self._cls: str = ""
        self._name: str = ""
        self._backstory: str = ""
        self._pending_options: list[str] = []
        self._pick_event: asyncio.Event | None = None
        self._picked_value: str = ""
        self._step: str = "rolls"
        self._done: bool = False

    def compose(self) -> ComposeResult:
        yield RichLog(id="log", markup=True, wrap=True, highlight=False)
        yield Static("", id="prompt", markup=True)
        yield OptionList(id="picker")
        yield Input(placeholder="Type your name and press Enter...", id="name-input")
        yield Footer()

    def on_mount(self) -> None:
        self._run_creation()

    @work(exclusive=True)
    async def _run_creation(self) -> None:
        log = self.query_one("#log", RichLog)

        log.write("[bold yellow]═══════════════════════════════════════════════[/bold yellow]")
        log.write("[bold yellow]  CHARACTER CREATION[/bold yellow]")
        log.write("[bold yellow]═══════════════════════════════════════════════[/bold yellow]\n")

        # ── Roll stats ────────────────────────────────────────────────────────
        log.write("[dim]Rolling stats: 4d6, drop lowest...[/dim]\n")
        await asyncio.sleep(0.1)

        for i in range(6):
            val, dice = _roll_4d6_drop_lowest()
            self._rolled.append(val)
            dice_sorted = sorted(dice, reverse=True)
            dropped = min(dice)
            kept = [d for d in dice_sorted]
            kept_str = " ".join(f"[{'green' if d != dropped else 'red dim'}]{d}[/{'green' if d != dropped else 'red dim'}]" for d in kept)
            log.write(f"  Roll {i+1}:  [bold]{val:2d}[/bold]   [{kept_str}  [dim]drop {dropped}[/dim]]")
            await asyncio.sleep(0.12)

        log.write("")

        # ── Assign stats ──────────────────────────────────────────────────────
        self._remaining = list(enumerate(self._rolled, 1))

        for stat in STATS:
            options = [f"{v:2d}  (roll {i})" for i, v in self._remaining]
            picked = await self._show_picker(options, f"Assign to [bold cyan]{stat}[/bold cyan]:")
            if self._done:
                return
            idx = options.index(picked)
            _, val = self._remaining.pop(idx)
            self._stats[stat] = val
            log.write(f"  [dim]{stat}[/dim] ← [bold cyan]{val}[/bold cyan]")
            await asyncio.sleep(0.05)

        log.write("")

        # ── Race ──────────────────────────────────────────────────────────────
        race = await self._show_picker(RACES, "Choose your [bold]race[/bold]:")
        if self._done:
            return
        self._race = race
        log.write(f"  Race  ← [bold]{race}[/bold]\n")
        await asyncio.sleep(0.05)

        # ── Class ─────────────────────────────────────────────────────────────
        cls = await self._show_picker(CLASSES, "Choose your [bold]class[/bold]:")
        if self._done:
            return
        self._cls = cls
        log.write(f"  Class ← [bold]{cls}[/bold]\n")
        await asyncio.sleep(0.05)

        # ── Name ──────────────────────────────────────────────────────────────
        name = await self._show_name_input()
        if self._done:
            return
        if not name:
            _NAMES = ["Aelindra", "Brom", "Caelith", "Dorren", "Esvele",
                      "Farryn", "Gundren", "Halia", "Ivor", "Jessa"]
            name = random.choice(_NAMES)
        self._name = name
        log.write(f"  Name  ← [bold yellow]{name}[/bold yellow]\n")
        await asyncio.sleep(0.1)

        # ── Backstory ─────────────────────────────────────────────────────────
        self._set_prompt("[dim]Generating backstory...[/dim]")
        await asyncio.sleep(0.1)
        backstory = await _generate_backstory(self._name, self._race, self._cls, self._stats)
        if self._done:
            return
        self._backstory = backstory
        self._set_prompt("")
        log.write(f"[italic dim]{backstory}[/italic dim]\n")

        # ── Summary ───────────────────────────────────────────────────────────
        con_mod = (self._stats["CON"] - 10) // 2
        hp = _BASE_HP.get(self._cls, 8) + con_mod
        log.write("[bold yellow]═══════════════════════════════════════════════[/bold yellow]")
        log.write(f"  [bold yellow]{self._name}[/bold yellow]  [dim]{self._race} {self._cls}[/dim]")
        log.write(f"  HP [green]{hp}[/green]")
        stats_line = "  ".join(f"[dim]{s}[/dim] [cyan]{v}[/cyan]" for s, v in self._stats.items())
        log.write(f"  {stats_line}")
        log.write("[bold yellow]═══════════════════════════════════════════════[/bold yellow]")

        await self._show_picker(["Begin Adventure"], "Ready?")
        self._finish()

    def _finish(self) -> None:
        if self._done:
            return
        self._done = True
        con_mod = (self._stats["CON"] - 10) // 2
        hp = _BASE_HP.get(self._cls, 8) + con_mod
        char = Character(
            name=self._name, race=self._race, cls=self._cls,
            stats=self._stats, backstory=self._backstory,
            max_hp=hp, hp=hp,
        )
        assign_starting_gear(char)
        self.app.pop_screen()
        self.app.on_character_created(char)

    # ── Picker helpers ────────────────────────────────────────────────────────

    async def _show_picker(self, options: list[str], prompt: str) -> str:
        picker = self.query_one("#picker", OptionList)
        picker.clear_options()
        for opt in options:
            picker.add_option(Option(opt))
        self._pending_options = options
        self._set_prompt(prompt)
        picker.add_class("active")
        picker.focus()

        self._pick_event = asyncio.Event()
        await self._pick_event.wait()
        picker.remove_class("active")
        self._set_prompt("")
        return self._picked_value

    async def _show_name_input(self) -> str:
        inp = self.query_one("#name-input", Input)
        self._set_prompt("What is your [bold]name[/bold]?  [dim](Enter to confirm, blank for random)[/dim]")
        inp.add_class("active")
        inp.focus()

        self._pick_event = asyncio.Event()
        await self._pick_event.wait()
        inp.remove_class("active")
        self._set_prompt("")
        return self._picked_value

    def _set_prompt(self, text: str) -> None:
        self.query_one("#prompt", Static).update(text)

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if not self._pick_event:
            return
        # Use the option index to look up the original string (avoids markup issues)
        idx = event.option_list.highlighted or 0
        if 0 <= idx < len(self._pending_options):
            self._picked_value = self._pending_options[idx]
        else:
            self._picked_value = str(event.option.prompt)
        self._pick_event.set()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if not self._pick_event:
            return
        self._picked_value = event.value.strip()
        event.input.clear()
        self._pick_event.set()

    def action_random_character(self) -> None:
        """Dev shortcut: generate a fully random character instantly."""
        _NAMES = ["Aelindra", "Brom", "Caelith", "Dorren", "Esvele",
                  "Farryn", "Gundren", "Halia", "Ivor", "Jessa"]
        rolls = [sum(sorted([random.randint(1, 6) for _ in range(4)])[1:]) for _ in range(6)]
        random.shuffle(rolls)
        self._stats = dict(zip(STATS, rolls))
        self._race = random.choice(RACES)
        self._cls = random.choice(CLASSES)
        self._name = random.choice(_NAMES)
        self._backstory = f"A {self._race} {self._cls} of mysterious origin."
        # Unblock any pending picker so the worker exits cleanly (its _finish call will no-op)
        if self._pick_event and not self._pick_event.is_set():
            self._picked_value = ""
            self._pick_event.set()
        self._finish()

    def action_back(self) -> None:
        self.app.pop_screen()
