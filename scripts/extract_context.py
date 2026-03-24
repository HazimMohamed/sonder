#!/usr/bin/env python3
"""
Extract a ClassifierContext from a debug snapshot and optionally run the classifiers live.

Usage:
  python3 scripts/extract_context.py            # most recent debug snapshot (-1)
  python3 scripts/extract_context.py -2         # second-most-recent
  python3 scripts/extract_context.py path/to/dungeon_save.debug_s1r2_Farryn.json
  python3 scripts/extract_context.py -1 --run   # also run classifiers live

The printed output is ready to paste into tests/test_tm_classifiers.py.
Set expected= to what the result SHOULD be, then run pytest.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

# Make dungeon root importable
_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(_ROOT))

from engine.turn_manager import ClassifierContext, _classify_action, _classify_direction


def _find_snapshots() -> list[Path]:
    """Return debug snapshot files sorted newest-first."""
    save_dir = _ROOT
    snapshots = sorted(
        save_dir.glob("dungeon_save.debug_*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return snapshots


def _extract_context(snapshot_path: Path) -> tuple[ClassifierContext, str]:
    """
    Parse a debug snapshot and return (ClassifierContext, label).
    The snapshot is saved just after an utterance is appended to the transcript,
    so transcript[-1] is the utterance being classified.
    """
    data = json.loads(snapshot_path.read_text(encoding="utf-8"))

    transcript = data.get("transcript", [])
    if not transcript:
        raise ValueError("Snapshot has no transcript entries")

    last_entry = transcript[-1]
    actor = last_entry["speaker"]
    utterance = last_entry["text"]

    characters = data.get("characters", {})
    actor_data = characters.get(actor, {})
    actor_cls = actor_data.get("cls", "")

    initiative_order = data.get("initiative_order", list(characters.keys()))
    party_names = [n for n in initiative_order if n != actor]

    # Previous speaker (entry before the utterance, if it's a party member)
    prev_entry = transcript[-2] if len(transcript) >= 2 else None
    last_speaker = ""
    if prev_entry and prev_entry["speaker"] in party_names:
        last_speaker = prev_entry["speaker"]

    # Most recent DM narration
    dm_entries = [e for e in transcript[:-1] if e.get("speaker") == "Dungeon Master"]
    last_dm_text = dm_entries[-1]["text"] if dm_entries else ""

    # Combat flag (GameState doesn't serialize combat_active directly but we can infer)
    # The save format doesn't include combat_active top-level; default False
    combat_active = False

    ctx = ClassifierContext(
        utterance=utterance,
        actor=actor,
        actor_cls=actor_cls,
        party_names=party_names,
        last_speaker=last_speaker,
        combat_active=combat_active,
        last_dm_text=last_dm_text,
    )

    label = snapshot_path.stem.replace("dungeon_save.debug_", "")
    return ctx, label


def _repr_ctx(ctx: ClassifierContext) -> str:
    """Render a ClassifierContext as copy-pasteable Python."""
    lines = ["ClassifierContext("]
    lines.append(f"    utterance={ctx.utterance!r},")
    if ctx.actor:
        lines.append(f"    actor={ctx.actor!r},")
    if ctx.actor_cls:
        lines.append(f"    actor_cls={ctx.actor_cls!r},")
    if ctx.party_names:
        lines.append(f"    party_names={ctx.party_names!r},")
    if ctx.last_speaker:
        lines.append(f"    last_speaker={ctx.last_speaker!r},")
    if ctx.combat_active:
        lines.append(f"    combat_active=True,")
    if ctx.last_dm_text:
        # Truncate for readability; full text is used at runtime
        preview = ctx.last_dm_text[:200].replace("\n", " ")
        lines.append(f"    last_dm_text={preview!r},")
    lines.append(")")
    return "\n".join(lines)


def _print_test_snippets(ctx: ClassifierContext, label: str,
                          direction_result: str | None = ...,
                          action_result: bool | None = ...) -> None:
    sep = "─" * 60
    print(f"\n{sep}")
    print(f"  Snapshot: {label}")
    print(f"  Actor:    {ctx.actor} ({ctx.actor_cls})")
    print(f"  Party:    {ctx.party_names}")
    print(f"  Combat:   {ctx.combat_active}")
    print(f"  Utterance: {ctx.utterance!r}")
    if ctx.last_dm_text:
        print(f"  Last DM:  {ctx.last_dm_text[:100]!r}...")
    print(sep)

    if direction_result is not ...:
        print(f"\n  direction classifier → {direction_result!r}")
    if action_result is not ...:
        print(f"  action classifier   → {'ACTION' if action_result else 'SPEECH'}")

    ctx_repr = _repr_ctx(ctx)
    indent = lambda s: "\n".join("    " + l for l in s.splitlines())

    print(f"\n{'─'*60}")
    print("  Paste into tests/test_tm_classifiers.py:")
    print(f"{'─'*60}\n")

    print(f"DirectionCase(")
    print(f"    ctx={indent(ctx_repr).lstrip()},")
    dir_hint = repr(direction_result) if direction_result is not ... else "???"
    print(f"    expected={dir_hint},  # CHANGE to what it should return")
    print(f"    id={label!r},")
    print(f")\n")

    print(f"ActionCase(")
    print(f"    ctx={indent(ctx_repr).lstrip()},")
    act_hint = str(action_result) if action_result is not ... else "???"
    print(f"    expected={act_hint},  # True=ACTION, False=SPEECH")
    print(f"    id={label!r},")
    print(f")")
    print()


async def _run_live(ctx: ClassifierContext) -> tuple[str | None, bool]:
    print("\n  Running classifiers... ", end="", flush=True)
    direction, action = await asyncio.gather(
        _classify_direction(ctx),
        _classify_action(ctx),
    )
    print("done")
    return direction, action


def main() -> None:
    args = sys.argv[1:]
    run_live = "--run" in args
    args = [a for a in args if a != "--run"]

    # Resolve snapshot path
    snapshot_path: Path | None = None
    if args:
        arg = args[0]
        if arg.startswith("-") and arg[1:].lstrip("-").isdigit():
            # Negative index like -1, -2
            idx = int(arg)  # e.g. -1
            snapshots = _find_snapshots()
            if not snapshots:
                print("No debug snapshots found. Run the game with --dev first.")
                sys.exit(1)
            try:
                snapshot_path = snapshots[abs(idx) - 1]
            except IndexError:
                print(f"Only {len(snapshots)} snapshot(s) available. "
                      f"Requested index {idx}.")
                sys.exit(1)
        else:
            snapshot_path = Path(arg)
    else:
        snapshots = _find_snapshots()
        if not snapshots:
            print("No debug snapshots found. Run the game with --dev first.")
            sys.exit(1)
        snapshot_path = snapshots[0]

    if not snapshot_path.exists():
        print(f"File not found: {snapshot_path}")
        sys.exit(1)

    ctx, label = _extract_context(snapshot_path)

    if run_live:
        direction, action = asyncio.run(_run_live(ctx))
        _print_test_snippets(ctx, label, direction_result=direction, action_result=action)
    else:
        _print_test_snippets(ctx, label)


if __name__ == "__main__":
    main()
