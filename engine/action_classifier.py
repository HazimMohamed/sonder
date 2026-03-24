from __future__ import annotations

import json

from providers.anthropic import complete
from debug import log

_SYSTEM_BASE = """\
You extract mechanical effects from Dungeon Master narration in a D&D session.

Output a JSON array of action objects. Output [] if nothing mechanical happened.
Output ONLY valid JSON — no explanation, no markdown, no other text.

Action types and required fields:

  {"type":"damage",  "target":"CharName",  "amount":N}
    A PC takes damage from an enemy attack, trap, spell, or environmental hazard.

  {"type":"heal",    "target":"CharName",  "amount":N}
    A PC regains HP (not from using a potion — that is covered by "use").

  {"type":"pickup",  "character":"CharName", "item":"ItemName"}
    A PC finds, receives, or picks up an item (added to inventory).

  {"type":"equip",   "character":"CharName", "item":"ItemName"}
    A PC equips an item from their inventory.

  {"type":"unequip", "character":"CharName", "slot":"weapon"|"armor"|"offhand"}
    A PC removes equipped gear.

  {"type":"drop",    "character":"CharName", "item":"ItemName"}
    A PC loses, discards, or has an item destroyed or stolen.

  {"type":"give",    "from":"CharName", "to":"CharName", "item":"ItemName"}
    An item transfers between two characters.

  {"type":"use",     "character":"CharName", "item":"ItemName"}
    A PC uses a consumable item (e.g., drinks a health potion).

Rules:
- Only extract events that CLEARLY happened in the narration — not intentions or possibilities.
- For damage: only if the narration confirms a hit AND states a specific amount.
    YES: "Krag's club smashes into Jessa for 8 damage"
    YES: "Jessa takes 5 points of fire damage from the trap"
    NO:  "Krag swings at Jessa" (no confirmed hit, no amount)
    NO:  "The blow glances off her armour" (miss)
- The engine may have already resolved PC attack rolls (those appear as [ENGINE] fact lines).
  Do NOT re-extract damage from attacks the engine already processed.
- Only use character names from the known party list below.
  Damage to NPCs/enemies (not in that list) is managed narratively — skip it.
- Prefer known item names. Unknown items: extract with the name exactly as written.
"""


async def classify_dm_actions(
    dm_text: str,
    character_names: list[str],
    item_names: list[str],
) -> list[dict]:
    """Extract mechanical actions from DM narration. Returns a (possibly empty) list of action dicts."""
    names_str = ", ".join(character_names) if character_names else "none"
    items_str = ", ".join(item_names) if item_names else "none"
    system = _SYSTEM_BASE + f"\nKnown party members: {names_str}\nKnown items: {items_str}\n"

    try:
        result = await complete(
            model="haiku",
            system_prompt=system,
            messages=[{"role": "user", "content": dm_text}],
            temperature=0.0,
            max_tokens=300,
        )
        raw = result["text"].strip()
        # Strip markdown code fences if model wraps JSON
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        actions = json.loads(raw)
        if not isinstance(actions, list):
            return []
        log(f"ACLF  extracted {len(actions)} action(s): {actions}")
        return actions
    except Exception as e:
        log(f"ACLF  parse error: {e}", level="warning")
        return []
