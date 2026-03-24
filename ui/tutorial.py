from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Footer, RichLog, Static

_TUTORIAL_TEXT = """\
[bold]═══════════════════════════════════════════════════════[/bold]
[bold yellow]  HOW TO PLAY[/bold yellow]
[bold]═══════════════════════════════════════════════════════[/bold]

[bold cyan]WHAT'S HAPPENING[/bold cyan]
  You are adventuring with AI companions. A language model
  plays the Dungeon Master and narrates the world. Your
  companions are also language models with their own
  personalities — they think, react, and act autonomously.

[bold cyan]SCENES[/bold cyan]
  The adventure is divided into scenes — a room, an
  encounter, a tense conversation. Each scene has a clear
  start (the DM sets the backdrop) and a clear end (the
  DM writes [SCENE_END]). Think of a scene like an act in
  a play: it ends when the narrative moment is resolved,
  not on a timer.

[bold cyan]TURNS AND INITIATIVE[/bold cyan]
  At the start of each scene, everyone rolls for
  initiative (d20 + DEX modifier). Highest goes first.
  The order is shown in the character panel on the right.
  When it's your turn, you'll see action suggestions —
  pick one or type anything you like.

[bold cyan]ACTIONS vs. SPEECH[/bold cyan]
  ┌───────────────────────────────────────────────────┐
  │  [bold green]SPEECH is always free.[/bold green] No turn required.        │
  │  You can talk as long as you want:                │
  │    • Ask the DM a question                        │
  │    • Chat with your companions                    │
  │    • Interrogate an NPC                           │
  │    • Think out loud                               │
  │                                                   │
  │  [bold red]ACTIONS consume your turn:[/bold red]                        │
  │    • Attack, cast a spell, use an item            │
  │    • Pick a lock, disarm a trap                   │
  │    • Perform a skill check                        │
  │    • Move to a new location                       │
  └───────────────────────────────────────────────────┘

  The Turn Manager decides whether your input was an
  action or speech. It watches for verbs like "I attack",
  "I cast", "I try to sneak past". When you just talk,
  your turn stays open.

[bold cyan]YOUR COMPANIONS[/bold cyan]
  AI companions act on their own initiative. They will
  question your choices, come up with their own plans, and
  sometimes do something unexpected. Address them by name
  to direct a question at them specifically.

    [dim]"Sylvia, is this door trapped?"[/dim]

[bold cyan]INVENTORY AND EQUIPMENT[/bold cyan]
  Your starting gear is equipped automatically. The DM may
  give you new items during the adventure. Equip or swap
  gear by telling the DM or your companions what you want
  to do — the engine handles the rest. Your AC updates
  live when armor or a shield is equipped or removed.

[bold cyan]HP AND CONDITIONS[/bold cyan]
  Your HP and AC are shown in the character panel on the
  right. The engine tracks all PC damage and healing. If
  you fall to 0 HP, the DM takes over immediately.

[bold cyan]SAVING[/bold cyan]
  The game saves automatically after each scene. Use
  [bold]Continue[/bold] from the main menu to resume where you left off.

[bold]═══════════════════════════════════════════════════════[/bold]
  [bold yellow]Press ENTER or SPACE to begin your adventure.[/bold yellow]
[bold]═══════════════════════════════════════════════════════[/bold]
"""


class TutorialScreen(Screen):
    CSS = """
    TutorialScreen {
        align: center top;
        padding: 1 4;
    }
    #tutorial-log {
        border: round $primary-darken-2;
        padding: 0 2;
        height: 1fr;
        width: 62;
    }
    #tutorial-hint {
        text-align: center;
        color: $text-muted;
        margin-top: 1;
    }
    """

    BINDINGS = [
        Binding("enter", "begin", "Begin", show=True),
        Binding("space", "begin", "Begin", show=False),
    ]

    def __init__(self, character_name: str = "Adventurer", **kwargs):
        super().__init__(**kwargs)
        self._character_name = character_name

    def compose(self) -> ComposeResult:
        yield RichLog(id="tutorial-log", markup=True, wrap=True, highlight=False)
        yield Static("[dim]↑↓ scroll   Enter / Space to begin[/dim]", id="tutorial-hint", markup=True)
        yield Footer()

    def on_mount(self) -> None:
        log = self.query_one("#tutorial-log", RichLog)
        log.write(f"\n[bold dim]Welcome, {self._character_name}.[/bold dim]\n")
        log.write(_TUTORIAL_TEXT)

    def action_begin(self) -> None:
        self.app.pop_screen()
        self.app.on_tutorial_done()
