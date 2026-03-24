from __future__ import annotations

import random

from providers.anthropic import complete
from engine.characters import (
    Character, RACES, CLASSES, STATS,
    _BASE_HP, _PRIMARY_STAT, roll_4d6_drop_lowest, assign_starting_gear,
)

_NAMES = [
    "Aelindra", "Brom", "Caelith", "Dorren", "Esvele", "Farryn",
    "Gundren", "Halia", "Ivor", "Jessa", "Kira", "Lorn", "Mira",
    "Nyx", "Oryn", "Petra", "Quinn", "Rael", "Serra", "Thorn",
    "Ulric", "Vex", "Wren", "Xandria", "Yara", "Zephyr",
]


async def _generate_name(personality: str, fallback: str) -> str:
    result = await complete(
        model="haiku",
        system_prompt=(
            "Generate a single fantasy character name suitable for a D&D companion. "
            "Respond with only the name — no explanation, no punctuation."
        ),
        messages=[{"role": "user", "content": f"Personality: {personality[:200]}"}],
        temperature=0.9,
        max_tokens=10,
    )
    name = result["text"].strip().split()[0] if result["text"].strip() else ""
    return name if name else fallback


async def _generate_companion_backstory(name: str, race: str, cls: str, personality: str) -> str:
    result = await complete(
        model="haiku",
        system_prompt="Write one vivid sentence of backstory for a D&D companion character.",
        messages=[{"role": "user", "content": f"{name}, a {race} {cls}. Personality: {personality or 'adventurous'}."}],
        temperature=0.9,
        max_tokens=60,
    )
    return result["text"].strip()


async def auto_build_companion(
    model: str,
    personality: str,
    exclude_names: set[str],
    name: str | None = None,
) -> Character:
    """Build a fully-rolled companion Character with starting gear assigned."""
    race = random.choice(RACES)
    cls = random.choice(CLASSES)

    rolled = sorted([roll_4d6_drop_lowest()[0] for _ in range(6)], reverse=True)
    primary = _PRIMARY_STAT.get(cls, "STR")
    secondary = [s for s in STATS if s != primary]
    random.shuffle(secondary)
    stats = dict(zip([primary] + secondary, rolled))

    if name is None:
        pool = [n for n in _NAMES if n not in exclude_names]
        fallback = random.choice(pool) if pool else "Adventurer"
        name = await _generate_name(personality, fallback)

    backstory = await _generate_companion_backstory(name, race, cls, personality)
    hp = _BASE_HP.get(cls, 8) + (stats["CON"] - 10) // 2

    char = Character(
        name=name, race=race, cls=cls,
        stats=stats, backstory=backstory,
        max_hp=hp, hp=hp,
    )
    assign_starting_gear(char)
    return char
