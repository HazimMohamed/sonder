from __future__ import annotations

from pathlib import Path

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Footer, OptionList, Static
from textual.widgets.option_list import Option


_TITLE_ART = """\
[bold yellow]
  ████████╗██╗  ██╗███████╗
  ╚══██╔══╝██║  ██║██╔════╝
     ██║   ███████║█████╗
     ██║   ██╔══██║██╔══╝
     ██║   ██║  ██║███████╗
     ╚═╝   ╚═╝  ╚═╝╚══════╝

  ███████╗██╗   ██╗███╗   ██╗██╗  ██╗███████╗███╗   ██╗
  ██╔════╝██║   ██║████╗  ██║██║ ██╔╝██╔════╝████╗  ██║
  ███████╗██║   ██║██╔██╗ ██║█████╔╝ █████╗  ██╔██╗ ██║
  ╚════██║██║   ██║██║╚██╗██║██╔═██╗ ██╔══╝  ██║╚██╗██║
  ███████║╚██████╔╝██║ ╚████║██║  ██╗███████╗██║ ╚████║
  ╚══════╝ ╚═════╝ ╚═╝  ╚═══╝╚═╝  ╚═╝╚══════╝╚═╝  ╚═══╝
          ██╗   ██╗ █████╗ ██╗   ██╗██╗  ████████╗
          ██║   ██║██╔══██╗██║   ██║██║  ╚══██╔══╝
          ██║   ██║███████║██║   ██║██║     ██║
          ╚██╗ ██╔╝██╔══██║██║   ██║██║     ██║
           ╚████╔╝ ██║  ██║╚██████╔╝███████╗██║
            ╚═══╝  ╚═╝  ╚═╝ ╚═════╝ ╚══════╝╚═╝
[/bold yellow]
[dim]         An AI Dungeon Adventure[/dim]
"""


class TitleScreen(Screen):
    CSS = """
    TitleScreen {
        align: center middle;
    }
    #title-art {
        content-align: center middle;
        text-align: center;
        width: 70;
        padding: 1 0;
    }
    #menu {
        width: 30;
        border: round $accent;
        margin-top: 1;
    }
    """

    BINDINGS = [Binding("q", "quit", "Quit", show=True)]

    def __init__(self, save_path: str = "dungeon_save.json", **kwargs):
        super().__init__(**kwargs)
        self._save_path = save_path
        self._has_save = Path(save_path).exists()

    def compose(self) -> ComposeResult:
        yield Static(_TITLE_ART, id="title-art", markup=True)
        menu = OptionList(id="menu")
        yield menu
        yield Footer()

    def on_mount(self) -> None:
        menu = self.query_one("#menu", OptionList)
        menu.add_option(Option("New Game", id="new_game"))
        if self._has_save:
            menu.add_option(Option("Continue", id="continue"))
        else:
            menu.add_option(Option("Continue  [dim](no save)[/dim]", id="continue_disabled", disabled=True))
        menu.add_option(Option("Exit", id="exit"))
        menu.focus()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        option_id = event.option.id
        if option_id == "new_game":
            self.app.pop_screen()
            self.app.on_new_game()
        elif option_id == "continue":
            self.app.pop_screen()
            self.app.on_continue()
        elif option_id == "exit":
            self.app.exit()

    def action_quit(self) -> None:
        self.app.exit()
