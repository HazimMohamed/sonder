from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

# ── RACES / CLASSES / STATS ───────────────────────────────────────────────────

RACES   = ["Human", "Elf", "Dwarf", "Halfling", "Gnome", "Half-Orc", "Tiefling"]
CLASSES = ["Fighter", "Wizard", "Rogue", "Cleric", "Ranger", "Paladin",
           "Bard", "Druid", "Barbarian", "Monk"]
STATS   = ["STR", "DEX", "CON", "INT", "WIS", "CHA"]

# ── ITEM REGISTRY ─────────────────────────────────────────────────────────────

@dataclass
class Item:
    name: str
    kind: str               # "weapon" | "armor" | "shield" | "consumable" | "misc"
    damage_die: int = 0     # weapons: number of sides (4/6/8/10/12)
    damage_bonus: int = 0   # weapons: flat modifier added to damage roll
    ac_value: int = 0       # armor: base AC; shield: flat bonus to add
    heal_amount: int = 0    # consumables: HP restored on use
    description: str = ""

    def to_dict(self) -> dict:
        return {
            "name": self.name, "kind": self.kind,
            "damage_die": self.damage_die, "damage_bonus": self.damage_bonus,
            "ac_value": self.ac_value, "heal_amount": self.heal_amount,
            "description": self.description,
        }

    @staticmethod
    def from_dict(d: dict) -> "Item":
        return Item(**{k: v for k, v in d.items() if k in Item.__dataclass_fields__})


ITEM_REGISTRY: dict[str, Item] = {
    # Weapons
    "Unarmed Strike":  Item("Unarmed Strike",  "weapon", damage_die=4),
    "Dagger":          Item("Dagger",           "weapon", damage_die=4),
    "Quarterstaff":    Item("Quarterstaff",     "weapon", damage_die=6),
    "Shortsword":      Item("Shortsword",       "weapon", damage_die=6),
    "Scimitar":        Item("Scimitar",         "weapon", damage_die=6),
    "Mace":            Item("Mace",             "weapon", damage_die=6),
    "Handaxe":         Item("Handaxe",          "weapon", damage_die=6),
    "Rapier":          Item("Rapier",           "weapon", damage_die=8),
    "Longsword":       Item("Longsword",        "weapon", damage_die=8),
    "Longbow":         Item("Longbow",          "weapon", damage_die=8),
    "Battleaxe":       Item("Battleaxe",        "weapon", damage_die=8),
    "Warhammer":       Item("Warhammer",        "weapon", damage_die=8),
    "Greataxe":        Item("Greataxe",         "weapon", damage_die=12),
    "Greatsword":      Item("Greatsword",       "weapon", damage_die=12),
    # Armor
    "Robes":           Item("Robes",            "armor",  ac_value=10),
    "Leather Armor":   Item("Leather Armor",    "armor",  ac_value=11),
    "Studded Leather": Item("Studded Leather",  "armor",  ac_value=12),
    "Hide Armor":      Item("Hide Armor",       "armor",  ac_value=13),
    "Scale Mail":      Item("Scale Mail",       "armor",  ac_value=14),
    "Chainmail":       Item("Chainmail",        "armor",  ac_value=16),
    "Plate Armor":     Item("Plate Armor",      "armor",  ac_value=18),
    # Shields / Offhand
    "Shield":          Item("Shield",           "shield", ac_value=2),
    "Wooden Shield":   Item("Wooden Shield",    "shield", ac_value=2),
    # Consumables
    "Health Potion":   Item("Health Potion",    "consumable", heal_amount=8),
    "Greater Potion":  Item("Greater Potion",   "consumable", heal_amount=16),
    # Misc
    "Thieves' Tools":  Item("Thieves' Tools",   "misc"),
    "Spellbook":       Item("Spellbook",        "misc"),
    "Torch":           Item("Torch",            "misc"),
    "Lute":            Item("Lute",             "misc"),
    "Rope":            Item("Rope",             "misc"),
    "Rations":         Item("Rations",          "misc"),
}

_STARTING_GEAR: dict[str, list[str]] = {
    "Fighter":   ["Longsword", "Shield", "Chainmail"],
    "Barbarian": ["Greataxe", "Hide Armor"],
    "Rogue":     ["Shortsword", "Leather Armor", "Thieves' Tools"],
    "Wizard":    ["Quarterstaff", "Robes", "Spellbook"],
    "Cleric":    ["Mace", "Shield", "Scale Mail"],
    "Paladin":   ["Longsword", "Shield", "Plate Armor"],
    "Druid":     ["Scimitar", "Wooden Shield", "Hide Armor"],
    "Ranger":    ["Longbow", "Shortsword", "Studded Leather"],
    "Monk":      ["Unarmed Strike", "Robes"],
    "Bard":      ["Rapier", "Leather Armor", "Lute"],
}

# ── EQUIPMENT SLOT ────────────────────────────────────────────────────────────

@dataclass
class Equipment:
    weapon: Item | None = None
    armor: Item | None = None
    offhand: Item | None = None

    def to_dict(self) -> dict:
        return {
            "weapon":  self.weapon.to_dict()  if self.weapon  else None,
            "armor":   self.armor.to_dict()   if self.armor   else None,
            "offhand": self.offhand.to_dict() if self.offhand else None,
        }

    @staticmethod
    def from_dict(d: dict) -> "Equipment":
        return Equipment(
            weapon  = Item.from_dict(d["weapon"])  if d.get("weapon")  else None,
            armor   = Item.from_dict(d["armor"])   if d.get("armor")   else None,
            offhand = Item.from_dict(d["offhand"]) if d.get("offhand") else None,
        )

# ── AC / DAMAGE TABLES ────────────────────────────────────────────────────────

_BASE_AC: dict[str, int] = {
    "Fighter": 16, "Paladin": 16,
    "Barbarian": 14, "Ranger": 14,
    "Rogue": 13, "Monk": 13,
    "Cleric": 14, "Druid": 12, "Bard": 12, "Wizard": 11,
}

_CLASS_DAMAGE_DIE: dict[str, int] = {
    "Fighter": 8, "Barbarian": 12, "Paladin": 8, "Ranger": 8,
    "Rogue": 6, "Monk": 6, "Cleric": 6, "Druid": 4, "Bard": 8, "Wizard": 4,
}

_PRIMARY_STAT: dict[str, str] = {
    "Fighter": "STR", "Barbarian": "STR", "Paladin": "STR",
    "Rogue": "DEX", "Ranger": "DEX", "Monk": "DEX",
    "Wizard": "INT",
    "Cleric": "WIS", "Druid": "WIS",
    "Bard": "CHA",
}

_BASE_HP: dict[str, int] = {
    "Barbarian": 12,
    "Fighter": 10, "Paladin": 10,
    "Ranger": 8, "Druid": 8, "Cleric": 8, "Rogue": 8, "Bard": 8, "Monk": 8,
    "Wizard": 6,
}

# ── CHARACTER ─────────────────────────────────────────────────────────────────

@dataclass
class Character:
    name: str
    race: str
    cls: str
    stats: dict[str, int]
    backstory: str = ""
    max_hp: int = 0
    hp: int = 0
    ac: int = 10
    inventory: list[Item] = field(default_factory=list)
    equipment: Equipment = field(default_factory=Equipment)
    conditions: list[str] = field(default_factory=list)

    def modifier(self, stat: str) -> int:
        return (self.stats[stat] - 10) // 2

    def primary_modifier(self) -> int:
        return self.modifier(_PRIMARY_STAT.get(self.cls, "STR"))

    def sheet(self) -> str:
        """One-block character sheet for DM system prompt."""
        stats_str = "  ".join(f"{s} {v}" for s, v in self.stats.items())
        equipped_parts = []
        if self.equipment.weapon:
            equipped_parts.append(f"{self.equipment.weapon.name} (d{self.equipment.weapon.damage_die})")
        if self.equipment.armor:
            equipped_parts.append(self.equipment.armor.name)
        if self.equipment.offhand:
            equipped_parts.append(self.equipment.offhand.name)
        equipped_str = ", ".join(equipped_parts) if equipped_parts else "—"
        inv_names = [i.name for i in self.inventory]
        inv_str = ", ".join(inv_names) if inv_names else "—"
        cond_str = ", ".join(self.conditions) if self.conditions else "—"
        return (
            f"{self.name} | {self.race} {self.cls} | HP {self.hp}/{self.max_hp} | AC {self.ac}\n"
            f"  Stats: {stats_str}\n"
            f"  Backstory: {self.backstory}\n"
            f"  Equipped: {equipped_str}\n"
            f"  Inventory: {inv_str}\n"
            f"  Conditions: {cond_str}"
        )

    def to_dict(self) -> dict:
        return {
            "name": self.name, "race": self.race, "cls": self.cls,
            "stats": self.stats, "backstory": self.backstory,
            "max_hp": self.max_hp, "hp": self.hp, "ac": self.ac,
            "inventory": [i.to_dict() for i in self.inventory],
            "equipment": self.equipment.to_dict(),
            "conditions": self.conditions,
        }

    @staticmethod
    def from_dict(d: dict) -> "Character":
        c = Character(
            name=d["name"], race=d["race"], cls=d["cls"], stats=d["stats"],
            backstory=d.get("backstory", ""),
            max_hp=d.get("max_hp", 0), hp=d.get("hp", 0), ac=d.get("ac", 10),
            conditions=d.get("conditions", []),
        )
        c.inventory = [Item.from_dict(i) for i in d.get("inventory", [])]
        c.equipment = Equipment.from_dict(d.get("equipment", {}))
        return c


# ── ACTION RESULT ─────────────────────────────────────────────────────────────

@dataclass
class ActionResult:
    actor: str
    target: str
    roll: int
    total: int
    hit: bool
    damage: int
    description: str


# ── GAME STATE ────────────────────────────────────────────────────────────────

@dataclass
class GameState:
    scene: int = 1
    round: int = 1
    combat_active: bool = False
    initiative_order: list[str] = field(default_factory=list)
    acted_this_round: set = field(default_factory=set)
    characters: dict[str, Character] = field(default_factory=dict)
    scene_backdrop_given: bool = False
    total_cost: float = 0.0
    transcript: list[dict] = field(default_factory=list)
    tutorial_seen: bool = False
    current_speaker: str = ""
    active_turn_holder: str = ""


# ── AC CALCULATION ────────────────────────────────────────────────────────────

def recalculate_ac(character: Character) -> None:
    dex_mod = (character.stats["DEX"] - 10) // 2
    base = (
        character.equipment.armor.ac_value
        if character.equipment.armor
        else _BASE_AC.get(character.cls, 10)
    )
    shield_bonus = (
        character.equipment.offhand.ac_value
        if character.equipment.offhand and character.equipment.offhand.kind == "shield"
        else 0
    )
    character.ac = base + max(0, dex_mod) + shield_bonus


# ── STARTING GEAR ─────────────────────────────────────────────────────────────

def assign_starting_gear(character: Character) -> None:
    """Populate inventory and equip starting items for the character's class."""
    gear_names = _STARTING_GEAR.get(character.cls, ["Dagger"])
    for name in gear_names:
        item = ITEM_REGISTRY.get(name)
        if item:
            character.inventory.append(item)
    # Auto-equip: first weapon, first armor, first shield
    for item in list(character.inventory):
        if item.kind == "weapon" and character.equipment.weapon is None:
            equip(character, item.name)
        elif item.kind == "armor" and character.equipment.armor is None:
            equip(character, item.name)
        elif item.kind == "shield" and character.equipment.offhand is None:
            equip(character, item.name)
    recalculate_ac(character)


# ── INVENTORY FUNCTIONS ───────────────────────────────────────────────────────

def pick_up(character: Character, item: Item) -> None:
    character.inventory.append(item)


def drop(character: Character, item_name: str) -> Item | None:
    # Unequip first if needed
    eq = character.equipment
    for slot in ("weapon", "armor", "offhand"):
        slotted = getattr(eq, slot)
        if slotted and slotted.name == item_name:
            unequip(character, slot)
            break
    for i, item in enumerate(character.inventory):
        if item.name == item_name:
            character.inventory.pop(i)
            recalculate_ac(character)
            return item
    return None


def equip(character: Character, item_name: str) -> bool:
    item = next((i for i in character.inventory if i.name == item_name), None)
    if item is None:
        return False
    if item.kind == "weapon":
        if character.equipment.weapon:
            character.inventory.append(character.equipment.weapon)
        character.equipment.weapon = item
    elif item.kind == "armor":
        if character.equipment.armor:
            character.inventory.append(character.equipment.armor)
        character.equipment.armor = item
    elif item.kind == "shield":
        if character.equipment.offhand:
            character.inventory.append(character.equipment.offhand)
        character.equipment.offhand = item
    else:
        return False
    character.inventory.remove(item)
    recalculate_ac(character)
    return True


def unequip(character: Character, slot: str) -> bool:
    eq = character.equipment
    item = getattr(eq, slot, None)
    if item is None:
        return False
    setattr(eq, slot, None)
    character.inventory.append(item)
    recalculate_ac(character)
    return True


def give(giver: Character, receiver: Character, item_name: str) -> bool:
    item = drop(giver, item_name)
    if item is None:
        return False
    pick_up(receiver, item)
    return True


def use_consumable(character: Character, item_name: str) -> str | None:
    item = next((i for i in character.inventory if i.name == item_name), None)
    if item is None or item.kind != "consumable":
        return None
    if item.heal_amount > 0:
        healed = min(item.heal_amount, character.max_hp - character.hp)
        character.hp += healed
        character.inventory.remove(item)
        return f"{character.name} heals {healed} HP from {item.name} ({character.hp}/{character.max_hp})"
    character.inventory.remove(item)
    return f"{character.name} uses {item.name}"


# ── DICE ──────────────────────────────────────────────────────────────────────

def roll_4d6_drop_lowest() -> tuple[int, list[int]]:
    dice = [random.randint(1, 6) for _ in range(4)]
    return sum(sorted(dice)[1:]), dice


def _weapon_die(character: Character) -> int:
    if character.equipment.weapon and character.equipment.weapon.damage_die > 0:
        return character.equipment.weapon.damage_die
    return _CLASS_DAMAGE_DIE.get(character.cls, 6)


def roll_initiative(character: Character) -> tuple[int, int]:
    """Returns (total, raw_roll). Total = d20 + DEX modifier."""
    dex_mod = (character.stats["DEX"] - 10) // 2
    raw = random.randint(1, 20)
    return raw + dex_mod, raw


def resolve_attack(attacker: Character, defender: Character) -> ActionResult:
    """d20 + primary mod vs defender.ac; on hit rolls weapon die; updates defender.hp."""
    mod = attacker.primary_modifier()
    raw = random.randint(1, 20)
    total = raw + mod
    hit = total >= defender.ac or raw == 20
    damage = 0
    if hit:
        die = _weapon_die(attacker)
        damage = random.randint(1, die) + max(0, mod)
        defender.hp = max(0, defender.hp - damage)
    sign = "+" if mod >= 0 else ""
    if hit:
        desc = (
            f"{attacker.name} rolls d20{sign}{mod} = {total} vs AC {defender.ac} — HIT. "
            f"Damage: 1d{die}{'+' if mod > 0 else ''}{mod if mod != 0 else ''} = {damage}. "
            f"{defender.name} HP: {defender.hp}/{defender.max_hp}."
        )
    else:
        desc = (
            f"{attacker.name} rolls d20{sign}{mod} = {total} vs AC {defender.ac} — MISS."
        )
    return ActionResult(
        actor=attacker.name, target=defender.name,
        roll=raw, total=total, hit=hit, damage=damage,
        description=desc,
    )
