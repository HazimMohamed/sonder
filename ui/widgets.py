from __future__ import annotations

from textual.app import ComposeResult
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Static

from engine.characters import Character, GameState


class CharacterPanel(Widget):
    """Side panel showing player + companion stats, equipment, and session cost."""

    game_state: reactive[GameState | None] = reactive(None)

    DEFAULT_CSS = """
    CharacterPanel {
        width: 26;
        border: round $primary-darken-2;
        padding: 1 2;
        background: $surface;
        overflow-y: auto;
    }
    """

    def compose(self) -> ComposeResult:
        yield Static("", id="char-content", markup=True)

    def watch_game_state(self, gs: GameState | None) -> None:
        self.refresh_panel(gs)

    def refresh_panel(self, gs: GameState | None = None) -> None:
        if gs is None:
            gs = self.game_state
        if gs is None:
            return
        self.query_one("#char-content", Static).update(_render_panel(gs))


def _render_panel(gs: GameState) -> str:
    lines: list[str] = []

    for name, char in gs.characters.items():
        hp_ratio = char.hp / char.max_hp if char.max_hp > 0 else 0
        hp_colour = "green" if hp_ratio > 0.5 else "yellow" if hp_ratio > 0.2 else "red"
        is_first = name == list(gs.characters.keys())[0]

        if not is_first:
            lines.append("")
            lines.append("[dim]─────────────────────────[/dim]")
            lines.append("")

        lines.append(f"[bold yellow]{char.name}[/bold yellow]")
        lines.append(f"[dim]{char.race} {char.cls}[/dim]")
        lines.append(f"HP [{hp_colour}]{char.hp}[/{hp_colour}]/[dim]{char.max_hp}[/dim]  AC [cyan]{char.ac}[/cyan]")

        s = char.stats
        lines.append("")
        lines.append(f"[dim]STR[/dim] [cyan]{s['STR']:2}[/cyan]  [dim]DEX[/dim] [cyan]{s['DEX']:2}[/cyan]")
        lines.append(f"[dim]CON[/dim] [cyan]{s['CON']:2}[/cyan]  [dim]INT[/dim] [cyan]{s['INT']:2}[/cyan]")
        lines.append(f"[dim]WIS[/dim] [cyan]{s['WIS']:2}[/cyan]  [dim]CHA[/dim] [cyan]{s['CHA']:2}[/cyan]")

        # Equipment
        lines.append("")
        lines.append("[dim]── Equipped ──[/dim]")
        eq = char.equipment
        if eq.weapon:
            lines.append(f"  [white]{eq.weapon.name}[/white] [dim](d{eq.weapon.damage_die})[/dim]")
        if eq.armor:
            lines.append(f"  [white]{eq.armor.name}[/white]")
        if eq.offhand:
            lines.append(f"  [white]{eq.offhand.name}[/white]")
        if not eq.weapon and not eq.armor and not eq.offhand:
            lines.append("  [dim]—[/dim]")

        # Inventory
        if char.inventory:
            lines.append("")
            lines.append("[dim]── Bag ──[/dim]")
            for item in char.inventory:
                lines.append(f"  [dim]{item.name}[/dim]")

        # Conditions
        if char.conditions:
            lines.append("")
            lines.append("[dim]── Conditions ──[/dim]")
            for cond in char.conditions:
                lines.append(f"  [red]{cond}[/red]")

    # Initiative / current turn
    if gs.initiative_order:
        lines.append("")
        lines.append("[dim]── Turn Order ──[/dim]")
        for i, name in enumerate(gs.initiative_order):
            if name == gs.current_speaker:
                marker = "[bold green]▶[/bold green] "
                label = f"[bold]{name}[/bold]"
            elif name in gs.acted_this_round:
                marker = "  "
                label = f"[dim]{name}[/dim]"
            else:
                marker = "[dim]○[/dim] "
                label = name
            lines.append(f"{marker}{label}")

    # Current speaker if it's the DM (not in initiative list)
    if gs.current_speaker == "Dungeon Master":
        lines.append("")
        lines.append("[bold green]▶ Dungeon Master[/bold green]")

    # Session cost
    lines.append("")
    lines.append("[dim]── Session ──[/dim]")
    lines.append("")
    lines.append(f"Cost   [green]${gs.total_cost:.4f}[/green]")
    lines.append(f"Scene  [dim]{gs.scene}[/dim]")

    return "\n".join(lines)
