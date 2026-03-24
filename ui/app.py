from __future__ import annotations

import asyncio
from typing import Any

from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Footer, Header, OptionList, RichLog, Static
from textual.widgets.option_list import Option

from engine.characters import ActionResult, GameState
from engine.session import Session
from ui.widgets import CharacterPanel


_COLOURS = {
    "Dungeon Master": "green",
    "player":         "yellow",
    "companion":      "cyan",
}

CSS = """
Screen { background: $surface-darken-1; }

#left {
    width: 1fr;
    margin-right: 1;
}

/* Outer container owns the border; RichLog + typing live inside it */
#history-panel {
    border: round $primary-darken-2;
    height: 1fr;
}

#history {
    padding: 0 1;
    height: 1fr;
}

#typing {
    height: 1;
    padding: 0 1;
    display: none;
}

#typing.active { display: block; }

#picker {
    border: round $accent;
    height: auto;
    max-height: 9;
    display: none;
}

#picker.active { display: block; }
"""


class DungeonApp(App):
    CSS = CSS
    TITLE = "The Sunken Vault"
    BINDINGS = [Binding("q", "quit", "Quit", show=True)]

    def __init__(self, save_path: str = "dungeon_save.json", **kwargs):
        super().__init__(**kwargs)
        self._save_path = save_path
        self._session: Session | None = None
        self._action_suggestions: list[str] = []
        self._human_input_event: asyncio.Event | None = None
        self._human_input_value: str = ""
        self._current_colour: str = "white"
        self._stream_buffer: str = ""

    def compose(self) -> ComposeResult:
        yield Header(show_clock=False)
        with Horizontal():
            with Vertical(id="left"):
                with Vertical(id="history-panel"):
                    yield RichLog(id="history", markup=True, wrap=True, highlight=False)
                    yield Static("", id="typing", markup=True)
                yield OptionList(id="picker")
            yield CharacterPanel(id="char-panel")
        yield Footer()

    def on_mount(self) -> None:
        from ui.title import TitleScreen
        self.push_screen(TitleScreen(save_path=self._save_path))

    # ── Screen callbacks ──────────────────────────────────────────────────────

    def on_new_game(self) -> None:
        self._start_new_game()

    def on_continue(self) -> None:
        self._continue_game()

    def on_tutorial_done(self) -> None:
        self._run_session()

    # ── New Game ──────────────────────────────────────────────────────────────

    def _start_new_game(self) -> None:
        from ui.creation import CharacterCreationScreen
        self.push_screen(CharacterCreationScreen())

    def on_character_created(self, player) -> None:
        """Called by CharacterCreationScreen when the player finishes creation."""
        self._build_session(player)

    @work(exclusive=True)
    async def _build_session(self, player) -> None:
        from engine.characters import GameState, Character
        from engine.companions import auto_build_companion
        from engine.session import Session
        from engine.turn_manager import TurnManager
        from agents.narrator import NarratorAgent
        from agents.participant import ParticipantAgent
        from pathlib import Path

        companion_configs: list[dict] = [
            {
                "model": "sonnet",
                "personality": (
                    "You are a bold, hot-headed warrior who charges in first and thinks second. "
                    "You have a dry sense of humour and a soft spot for the underdog."
                ),
            },
            {
                "model": "haiku",
                "personality": (
                    "You are a cautious, bookish scholar-turned-adventurer. "
                    "You prefer to observe before acting and often quote obscure texts at inopportune moments."
                ),
            },
        ]

        names_so_far = {player.name}
        companions: list[tuple[Character, dict]] = []

        for cfg in companion_configs:
            comp = await auto_build_companion(
                model=cfg["model"],
                personality=cfg["personality"],
                exclude_names=names_so_far,
            )
            names_so_far.add(comp.name)
            companions.append((comp, cfg))

        gs = GameState()
        gs.characters[player.name] = player
        for comp, _ in companions:
            gs.characters[comp.name] = comp

        campaign_path = Path(__file__).parent.parent / "campaigns" / "default.txt"
        try:
            campaign_guide = campaign_path.read_text(encoding="utf-8")
        except Exception:
            campaign_guide = "A classic dungeon delve. Ancient ruins, dangerous creatures, hidden treasure."

        party_sheets = "\n\n".join(c.sheet() for c in gs.characters.values())
        narrator = NarratorAgent(model="sonnet", campaign_guide=campaign_guide, party_sheets=party_sheets)

        all_names = list(gs.characters.keys())
        participant_list = []
        human_p = ParticipantAgent(character=player, model="sonnet", is_human=True,
                                   other_names=[n for n in all_names if n != player.name])
        participant_list.append(human_p)
        for comp, cfg in companions:
            p = ParticipantAgent(
                character=comp, model=cfg["model"], personality=cfg["personality"],
                other_names=[n for n in all_names if n != comp.name],
            )
            participant_list.append(p)

        tm = TurnManager(game_state=gs)
        session = Session(
            narrator=narrator, participants=participant_list,
            tm=tm, game_state=gs, save_path=self._save_path,
        )
        session._companion_configs = companion_configs
        self._session = session

        self.sub_title = f"Scene 1 · {player.name}"
        panel = self.query_one("#char-panel", CharacterPanel)
        panel.game_state = gs

        from ui.tutorial import TutorialScreen
        self.push_screen(TutorialScreen(character_name=player.name))

    # ── Continue ──────────────────────────────────────────────────────────────

    @work(exclusive=True)
    async def _continue_game(self) -> None:
        from engine.session import load_save
        from engine.characters import GameState, Character
        from engine.turn_manager import TurnManager
        from agents.narrator import NarratorAgent
        from agents.participant import ParticipantAgent
        from engine.session import Session
        from pathlib import Path

        saved = load_save(self._save_path)
        if not saved:
            log = self.query_one("#history", RichLog)
            log.write("[red]Failed to load save file.[/red]")
            return

        gs = GameState(
            scene=saved["scene"],
            total_cost=saved["total_cost"],
            tutorial_seen=saved.get("tutorial_seen", True),
        )
        for name, cdata in saved["characters"].items():
            gs.characters[name] = Character.from_dict(cdata)

        campaign_guide = ""
        campaign_path = Path(__file__).parent.parent / "campaigns" / "default.txt"
        try:
            campaign_guide = campaign_path.read_text(encoding="utf-8")
        except Exception:
            campaign_guide = "A classic dungeon delve."

        party_sheets = "\n\n".join(c.sheet() for c in gs.characters.values())

        narrator = NarratorAgent(model="sonnet", campaign_guide=campaign_guide, party_sheets=party_sheets)
        narrator.history = saved.get("narrator_history", [])

        companion_configs = saved.get("companion_configs", [])
        all_names = list(gs.characters.keys())
        chars = list(gs.characters.values())
        player = chars[0]

        participant_list = []
        human_p = ParticipantAgent(character=player, model="sonnet", is_human=True,
                                   other_names=[n for n in all_names if n != player.name])
        human_p.history = saved.get("participant_histories", {}).get(player.name, [])
        participant_list.append(human_p)

        ph = saved.get("participant_histories", {})
        for i, comp in enumerate(chars[1:]):
            cfg = companion_configs[i] if i < len(companion_configs) else {}
            p = ParticipantAgent(
                character=comp, model=cfg.get("model", "haiku"),
                personality=cfg.get("personality", ""),
                other_names=[n for n in all_names if n != comp.name],
            )
            p.history = ph.get(comp.name, [])
            participant_list.append(p)

        tm = TurnManager(game_state=gs)
        tm.history = saved.get("tm_history", [])

        session = Session(
            narrator=narrator, participants=participant_list,
            tm=tm, game_state=gs, save_path=self._save_path,
        )
        session._companion_configs = companion_configs
        self._session = session

        self.sub_title = f"Scene {gs.scene}"
        panel = self.query_one("#char-panel", CharacterPanel)
        panel.game_state = gs

        self._run_session()

    # ── Session runner ────────────────────────────────────────────────────────

    @work(exclusive=True)
    async def _run_session(self) -> None:
        if self._session is None:
            return

        await self._session.run(
            on_speak_start=self._on_speak_start,
            on_token=self._on_token,
            on_speak_end=self._on_speak_end,
            on_state_update=self._on_state_update,
            on_action_result=self._on_action_result,
            on_human_input=self._await_human_input,
        )

        log = self.query_one("#history", RichLog)
        log.write("\n[bold dim]─── The vault descends further into darkness... ───[/bold dim]")

    # ── Session callbacks ─────────────────────────────────────────────────────

    def _on_speak_start(self, speaker: str, colour: str) -> None:
        self._current_colour = colour
        self._stream_buffer = ""
        log = self.query_one("#history", RichLog)
        log.write(f"\n[bold {colour}]┌─ {speaker}[/bold {colour}]")
        log.write("│")
        typing = self.query_one("#typing", Static)
        typing.add_class("active")
        typing.update("│  ▌")

    def _on_token(self, char: str) -> None:
        self._stream_buffer += char
        if "\n" in self._stream_buffer:
            log = self.query_one("#history", RichLog)
            lines = self._stream_buffer.split("\n")
            for line in lines[:-1]:
                if line.strip():
                    log.write(f"│  {line}")
            self._stream_buffer = lines[-1]
        # Always show the partial current line live
        typing = self.query_one("#typing", Static)
        typing.update(f"│  {self._stream_buffer}▌")

    def _on_speak_end(self, speaker: str, result: dict) -> None:
        typing = self.query_one("#typing", Static)
        typing.remove_class("active")
        typing.update("")

        log = self.query_one("#history", RichLog)
        if self._stream_buffer.strip():
            log.write(f"│  {self._stream_buffer}")
        self._stream_buffer = ""

        log.write("│")
        latency = result.get("latency_ms", 0)
        cost = result.get("cost_usd", 0)
        footer = f"[dim]{latency:.0f}ms"
        if cost:
            footer += f" · ${cost:.5f}"
        footer += "[/dim]"
        log.write(f"└─ {footer}")

    def _on_state_update(self, gs: GameState) -> None:
        panel = self.query_one("#char-panel", CharacterPanel)
        panel.game_state = gs
        self.sub_title = f"Scene {gs.scene}"

    def _on_action_result(self, result: ActionResult) -> None:
        log = self.query_one("#history", RichLog)
        colour = "green" if result.hit else "red"
        log.write(f"[{colour}]  ⚔  {result.description}[/{colour}]")

    # ── Human input (picker) ──────────────────────────────────────────────────

    async def _await_human_input(self, suggestions: list[str]) -> str:
        log = self.query_one("#history", RichLog)
        picker = self.query_one("#picker", OptionList)

        # Find the human participant's name
        human_name = "You"
        if self._session:
            human_p = next((p for p in self._session.participants if p.is_human), None)
            if human_p:
                human_name = human_p.character.name

        log.write(f"\n[bold yellow]┌─ {human_name} (you)[/bold yellow]")
        log.write("│")

        # Ensure the typing indicator is hidden before showing picker
        typing = self.query_one("#typing", Static)
        typing.remove_class("active")
        typing.update("")

        picker.clear_options()
        for s in suggestions:
            picker.add_option(Option(s))
        picker.add_option(Option("Type your own..."))
        picker.add_class("active")
        picker.focus()
        self._action_suggestions = suggestions
        self._human_input_event = asyncio.Event()
        self._human_input_value = ""
        await self._human_input_event.wait()
        picker.remove_class("active")

        utterance = self._human_input_value
        log.write(f"│  [italic]{utterance}[/italic]")
        log.write("│")
        log.write("└─ ")
        return utterance

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if event.option_list.id != "picker":
            return
        picked = str(event.option.prompt)
        if "Type your own..." in picked:
            # TODO: open text input overlay — for now use last suggestion as fallback
            picked = self._action_suggestions[0] if self._action_suggestions else "I look around carefully."
        if self._human_input_event:
            self._human_input_value = picked
            self._human_input_event.set()

    def action_quit(self) -> None:
        self.exit()
