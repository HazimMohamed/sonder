"""
Classifier unit tests for TurnManager.

Workflow for a new bug:
  1. Run: python3 scripts/extract_context.py -1 --run
     → prints ClassifierContext from the last debug snapshot + live classifier results
  2. Copy the printed snippet, paste below, set expected= to what it SHOULD return
  3. pytest tests/test_tm_classifiers.py -x
  4. Fix the prompt until it passes — new case stays as regression fixture
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from engine.turn_manager import ClassifierContext, _classify_action, _classify_direction


# ── Test case types ───────────────────────────────────────────────────────────

@dataclass
class DirectionCase:
    ctx: ClassifierContext
    expected: str | None          # "DM", a party member name, or None
    fuzzy: frozenset = frozenset() # acceptable alternatives to expected
    id: str = ""                   # human-readable label for pytest output

    def __post_init__(self):
        if not self.id:
            self.id = self.ctx.utterance[:50]


@dataclass
class ActionCase:
    ctx: ClassifierContext
    expected: bool                 # True = ACTION, False = SPEECH
    id: str = ""

    def __post_init__(self):
        if not self.id:
            self.id = self.ctx.utterance[:50]


# ── Direction cases ───────────────────────────────────────────────────────────

DIRECTION_CASES: list[DirectionCase] = [
    DirectionCase(
        ctx=ClassifierContext(
            utterance='I lean over to Ostara. "We\'re heroes ma\'am, we don\'t need your coin"',
            actor="Farryn", actor_cls="Ranger",
            party_names=["Kael", "Sylvia"],
        ),
        expected="DM",
        id="named NPC not in party",
    ),
    DirectionCase(
        ctx=ClassifierContext(
            utterance="I tell the man we need shelter",
            actor="Farryn", actor_cls="Ranger",
            party_names=["Kael", "Sylvia"],
        ),
        expected="DM",
        id="generic NPC",
    ),
    DirectionCase(
        ctx=ClassifierContext(
            utterance="What does the door look like?",
            actor="Farryn", actor_cls="Ranger",
            party_names=["Kael", "Sylvia"],
        ),
        expected="DM",
        id="world question",
    ),
    DirectionCase(
        ctx=ClassifierContext(
            utterance="Kael, is this door trapped?",
            actor="Farryn", actor_cls="Ranger",
            party_names=["Kael", "Sylvia"],
        ),
        expected="Kael",
        id="direct party address by name",
    ),
    DirectionCase(
        ctx=ClassifierContext(
            utterance="Something feels off about this place",
            actor="Farryn", actor_cls="Ranger",
            party_names=["Kael", "Sylvia"],
        ),
        expected=None,
        id="undirected observation",
    ),
    DirectionCase(
        ctx=ClassifierContext(
            utterance="Yeah, good point",
            actor="Farryn", actor_cls="Ranger",
            party_names=["Kael", "Sylvia"],
            last_speaker="Kael",
        ),
        expected="Kael",
        fuzzy=frozenset({None}),  # short reply is ambiguous; None also acceptable
        id="ambiguous reply to previous speaker",
    ),
    DirectionCase(
        ctx=ClassifierContext(
            utterance="I ask the innkeeper about any recent disappearances",
            actor="Farryn", actor_cls="Ranger",
            party_names=["Kael", "Sylvia"],
        ),
        expected="DM",
        id="NPC by description",
    ),
    DirectionCase(
        ctx=ClassifierContext(
            utterance='"Sylvia, step back from that symbol. And get ready for whatever this is." I keep my eyes on the dark staircase and call down — "Pell? That you, lad?"',
            actor="Kael", actor_cls="Fighter",
            party_names=["Farryn", "Sylvia"],
        ),
        expected="DM",
        id="multi-target: party member + NPC → DM wins",
    ),
]


# ── Action cases ──────────────────────────────────────────────────────────────

ACTION_CASES: list[ActionCase] = [
    ActionCase(
        ctx=ClassifierContext(utterance="I attack the goblin with my sword",
                              actor="Farryn", actor_cls="Ranger"),
        expected=True,
    ),
    ActionCase(
        ctx=ClassifierContext(utterance="I try to pick the lock",
                              actor="Farryn", actor_cls="Ranger"),
        expected=True,
    ),
    ActionCase(
        ctx=ClassifierContext(utterance="I cast fireball at the group of orcs",
                              actor="Sylvia", actor_cls="Wizard"),
        expected=True,
    ),
    ActionCase(
        ctx=ClassifierContext(utterance="I move to the other side of the door",
                              actor="Farryn", actor_cls="Ranger", combat_active=True),
        expected=True,
    ),
    ActionCase(
        ctx=ClassifierContext(utterance="I grab the torch from the wall",
                              actor="Farryn", actor_cls="Ranger"),
        expected=True,
    ),
    ActionCase(
        ctx=ClassifierContext(utterance="What do you think about this, Kael?",
                              actor="Farryn", actor_cls="Ranger"),
        expected=False,
    ),
    ActionCase(
        ctx=ClassifierContext(utterance="I wonder if anyone lives here",
                              actor="Farryn", actor_cls="Ranger"),
        expected=False,
    ),
    ActionCase(
        ctx=ClassifierContext(utterance="Good idea, let's be careful",
                              actor="Farryn", actor_cls="Ranger"),
        expected=False,
    ),
    ActionCase(
        ctx=ClassifierContext(utterance="We're heroes ma'am, we don't need your coin",
                              actor="Farryn", actor_cls="Ranger"),
        expected=False,
    ),
    ActionCase(
        ctx=ClassifierContext(utterance="I agree with Sylvia on this one",
                              actor="Farryn", actor_cls="Ranger"),
        expected=False,
    ),
    ActionCase(
        ctx=ClassifierContext(
            utterance="Tell the woman that we don't need her coin. We do it to help the community, and give her a warm hug.",
            actor="Halia", actor_cls="Ranger",
        ),
        expected=False,
        id="social gesture (hug) is free speech",
    ),
]


# ── Tests ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("case", DIRECTION_CASES, ids=[c.id for c in DIRECTION_CASES])
async def test_direction_classifier(case: DirectionCase):
    result = await _classify_direction(case.ctx)
    acceptable = case.fuzzy | {case.expected}
    assert result in acceptable, (
        f"Expected one of {acceptable!r}, got {result!r}\n"
        f"  utterance:   {case.ctx.utterance!r}\n"
        f"  actor:       {case.ctx.actor} ({case.ctx.actor_cls})\n"
        f"  party:       {case.ctx.party_names}\n"
        f"  last_speaker:{case.ctx.last_speaker!r}\n"
        f"  combat:      {case.ctx.combat_active}\n"
        f"  last_dm:     {case.ctx.last_dm_text[:80]!r}"
    )


@pytest.mark.parametrize("case", ACTION_CASES, ids=[c.id for c in ACTION_CASES])
async def test_action_classifier(case: ActionCase):
    result = await _classify_action(case.ctx)
    assert result == case.expected, (
        f"Expected is_action={case.expected}, got {result}\n"
        f"  utterance: {case.ctx.utterance!r}\n"
        f"  actor:     {case.ctx.actor} ({case.ctx.actor_cls})\n"
        f"  combat:    {case.ctx.combat_active}"
    )
