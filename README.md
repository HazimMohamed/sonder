# Sonder

> *An AI-powered adventure engine. You play. Everyone else is a language model.*

<!-- SCREENSHOT: hero shot of the game in action — transcript on the left, party panel on the right -->

---

## What is this?

Sonder is an engine for running single-player tabletop RPG adventures where every character at the table is powered by a large language model. You type your actions in plain English. The Dungeon Master narrates the world, your companions have their own opinions, and a Turn Manager watches every utterance to decide who speaks next.

It ships with **The Sunken Vault**, a default campaign that drops you straight into the action.

It's not a chatbot with a D&D skin. It's a proper turn-based system — initiative order, HP tracking, equipment, conditions — with LLMs playing every role.

<!-- SCREENSHOT: close-up of the character panel showing HP bars, equipment, turn indicator -->

---

## How it works

```
You type something
      ↓
Turn Manager classifies it
  → Is this an action or free speech?
  → Who is it directed at?
      ↓
Engine resolves mechanics (attacks, damage, item effects)
      ↓
Dungeon Master narrates the consequence
      ↓
Companions respond on their own initiative
      ↓
Repeat
```

Speech is free — you can talk to your companions, question the DM, or think out loud without spending your turn. Only mechanical actions (attacks, skill checks, moving, picking things up) consume your action slot.

<!-- SCREENSHOT: action picker showing the three suggestions + TYPE YOUR OWN -->

---

## Features

- **Fully agentic party** — AI companions act on their own initiative, disagree with your choices, and sometimes do something unexpected
- **Real turn management** — initiative order, acted-this-round tracking, speech streaks, NPC routing
- **Live streaming** — DM narration streams token by token with a blinking cursor
- **Inventory & equipment** — weapons, armour, shields, consumables; AC recalculates live
- **Action classifier** — reads DM prose to extract mechanical effects (damage, pickups, equips) without fragile tag syntax
- **Mobile-friendly** — collapsible party panel, works on phone via Tailscale
- **Per-run debug logs** — every session writes a timestamped log for post-mortem inspection
- **Dev mode** — `./sonder.sh --dev` gives you initiative priority for testing

<!-- SCREENSHOT: mobile view with the party drawer open -->

---

## Stack

| Layer | Tech |
|---|---|
| LLM calls | Anthropic API (Claude Sonnet / Haiku) |
| Backend | Python · FastAPI · WebSockets |
| Frontend | React · Vite · NES.css |
| Transport | WebSocket with token-streaming |
| Testing | pytest · pytest-xdist · pytest-asyncio |

---

## Getting started

### Prerequisites

- Python 3.11+
- Node 18+
- An Anthropic API key

### Setup

```bash
git clone git@github.com:HazimMohamed/sonder.git
cd sonder-engine

# Backend
pip install -r requirements.txt
cp .env.example .env
# Add your ANTHROPIC_API_KEY to .env

# Frontend
cd web && npm install && cd ..
```

### Run

```bash
./sonder.sh          # production-ish
./sonder.sh --dev    # dev mode (you go first in initiative)
```

Open `http://localhost:5173` in your browser.

To play on your phone, make sure Tailscale is running — the URL will be printed on startup.

---

## Project structure

```
engine/
  characters.py        # Character, Item, Equipment, GameState, dice
  session.py           # Main run loop — orchestrates all agents
  turn_manager.py      # Classifies utterances, routes turns
  action_classifier.py # Extracts mechanical effects from DM prose
agents/
  narrator.py          # The Dungeon Master
  participant.py       # AI companions + human player
server/
  main.py              # FastAPI WebSocket bridge
web/
  src/                 # React frontend
campaigns/
  default.txt          # Campaign guide injected into DM system prompt
tests/
  test_tm_classifiers.py
scripts/
  extract_context.py   # Extract a ClassifierContext from a debug snapshot
```

---

## Testing

```bash
pytest tests/          # parallel (4 workers)
pytest tests/ -n 0     # sequential, useful for debugging
```

When you find a routing bug in the logs, use the extraction script to turn it into a test case:

```bash
python3 scripts/extract_context.py -1 --run
```

This loads the most recent debug snapshot, re-runs the classifiers live, and prints a ready-to-paste test fixture.

---

## Campaign

The default campaign guide lives in `campaigns/default.txt`. It's injected into the DM's system prompt at session start. Edit it freely to change the setting, tone, and lore.

---

<!-- SCREENSHOT: a particularly good moment of narration — something cinematic -->

---

*Built for fun. Best experienced at night with headphones.*
