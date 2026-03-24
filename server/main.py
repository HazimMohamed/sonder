from __future__ import annotations

import asyncio
import json
import random
import sys
from pathlib import Path

# Add dungeon root to sys.path so engine/agents/providers imports work
_DUNGEON_ROOT = Path(__file__).parent.parent
if str(_DUNGEON_ROOT) not in sys.path:
    sys.path.insert(0, str(_DUNGEON_ROOT))

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from engine.characters import (
    Character, GameState,
    RACES, CLASSES, STATS,
    _BASE_HP, assign_starting_gear,
    ActionResult,
)
from engine.companions import auto_build_companion
from engine.session import Session, load_save
from engine.turn_manager import TurnManager
from agents.narrator import NarratorAgent
from agents.participant import ParticipantAgent

app = FastAPI(title="Dungeon WebSocket Bridge")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

SAVE_PATH = str(_DUNGEON_ROOT / "dungeon_save.json")

COMPANION_POOL: list[dict] = [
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
    {
        "model": "haiku",
        "personality": (
            "You are a cheerful, silver-tongued rogue who treats every situation as a negotiation. "
            "You rarely resort to violence when a well-placed lie or a stolen key will do the job."
        ),
    },
]

_PLAYER_NAMES = [
    "Aelindra", "Brom", "Caelith", "Dorren", "Esvele",
    "Farryn", "Gundren", "Halia", "Ivor", "Jessa",
]


def _roll_4d6_drop_lowest() -> int:
    dice = [random.randint(1, 6) for _ in range(4)]
    return sum(sorted(dice)[1:])


def _build_random_player() -> Character:
    """Mirror the Ctrl+R dev shortcut from ui/creation.py."""
    rolls = [_roll_4d6_drop_lowest() for _ in range(6)]
    random.shuffle(rolls)
    stats = dict(zip(STATS, rolls))
    race = random.choice(RACES)
    cls = random.choice(CLASSES)
    name = random.choice(_PLAYER_NAMES)
    backstory = f"A {race} {cls} of mysterious origin."
    con_mod = (stats["CON"] - 10) // 2
    hp = _BASE_HP.get(cls, 8) + con_mod
    char = Character(
        name=name, race=race, cls=cls,
        stats=stats, backstory=backstory,
        max_hp=hp, hp=hp,
    )
    assign_starting_gear(char)
    return char


def _serialize_game_state(gs: GameState) -> dict:
    return {
        "scene": gs.scene,
        "round": gs.round,
        "current_speaker": gs.current_speaker,
        "active_turn_holder": gs.active_turn_holder,
        "initiative_order": gs.initiative_order,
        "acted_this_round": list(gs.acted_this_round),
        "total_cost": gs.total_cost,
        "characters": {
            name: char.to_dict()
            for name, char in gs.characters.items()
        },
    }


class GameSession:
    """Bridges a dungeon Session to a WebSocket connection."""

    def __init__(self, ws: WebSocket):
        self._ws = ws
        self._loop: asyncio.AbstractEventLoop | None = None
        self._human_input_event: asyncio.Event | None = None
        self._human_input_value: str = ""

    async def send(self, payload: dict) -> None:
        try:
            await self._ws.send_text(json.dumps(payload))
        except Exception:
            pass

    def _fire(self, payload: dict) -> None:
        """Fire-and-forget send from synchronous callbacks."""
        loop = self._loop
        if loop is not None:
            loop.create_task(self.send(payload))

    # ── Synchronous engine callbacks ──────────────────────────────────────────

    def on_speak_start(self, speaker: str, colour: str) -> None:
        self._fire({"type": "speak_start", "speaker": speaker, "colour": colour})

    def on_token(self, char: str) -> None:
        self._fire({"type": "token", "char": char})

    def on_speak_end(self, speaker: str, result: dict) -> None:
        self._fire({
            "type": "speak_end",
            "speaker": speaker,
            "latency_ms": result.get("latency_ms", 0),
            "cost_usd": result.get("cost_usd", 0.0),
            "text": result.get("text", ""),
        })

    def on_state_update(self, gs: GameState) -> None:
        self._fire({"type": "state_update", "game_state": _serialize_game_state(gs)})

    def on_action_result(self, result: ActionResult) -> None:
        self._fire({
            "type": "action_result",
            "actor": result.actor,
            "target": result.target,
            "roll": result.roll,
            "hit": result.hit,
            "damage": result.damage,
            "description": result.description,
        })

    def on_tm_note(self, text: str) -> None:
        self._fire({"type": "tm_note", "text": text})

    # ── Async human input callback ────────────────────────────────────────────

    async def on_human_input(self, suggestions: list[str]) -> str:
        await self.send({"type": "await_input", "suggestions": suggestions})
        self._human_input_event = asyncio.Event()
        self._human_input_value = ""
        await self._human_input_event.wait()
        return self._human_input_value

    def receive_human_input(self, utterance: str) -> None:
        self._human_input_value = utterance
        if self._human_input_event is not None:
            self._human_input_event.set()

    # ── Session runner ────────────────────────────────────────────────────────

    async def run_session(self, session: Session) -> None:
        self._loop = asyncio.get_running_loop()

        async def _receive_loop():
            """Continuously receive client messages and dispatch them."""
            while True:
                try:
                    raw = await self._ws.receive_text()
                    msg = json.loads(raw)
                    if msg.get("type") == "human_input":
                        self.receive_human_input(msg.get("utterance", ""))
                except WebSocketDisconnect:
                    break
                except Exception:
                    break

        session_task = asyncio.create_task(
            session.run(
                on_speak_start=self.on_speak_start,
                on_token=self.on_token,
                on_speak_end=self.on_speak_end,
                on_state_update=self.on_state_update,
                on_action_result=self.on_action_result,
                on_human_input=self.on_human_input,
                on_tm_note=self.on_tm_note,
            )
        )
        receive_task = asyncio.create_task(_receive_loop())

        done, pending = await asyncio.wait(
            {session_task, receive_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()

        # Check if the session completed normally vs an error
        for task in done:
            exc = task.exception()
            if exc is not None:
                await self.send({"type": "error", "message": str(exc)})
                return

        await self.send({"type": "game_over"})


async def _build_new_game_session(save_path: str, companion_count: int = 2) -> Session:
    companion_count = max(0, min(companion_count, len(COMPANION_POOL)))
    selected_configs = COMPANION_POOL[:companion_count]

    player = _build_random_player()
    names_so_far: set[str] = {player.name}
    companions: list[tuple] = []

    for cfg in selected_configs:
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

    campaign_path = _DUNGEON_ROOT / "campaigns" / "default.txt"
    try:
        campaign_guide = campaign_path.read_text(encoding="utf-8")
    except Exception:
        campaign_guide = "A classic dungeon delve. Ancient ruins, dangerous creatures, hidden treasure."

    party_sheets = "\n\n".join(c.sheet() for c in gs.characters.values())
    narrator = NarratorAgent(model="sonnet", campaign_guide=campaign_guide, party_sheets=party_sheets)

    all_names = list(gs.characters.keys())
    participant_list: list = []

    human_p = ParticipantAgent(
        character=player, model="sonnet", is_human=True,
        other_names=[n for n in all_names if n != player.name],
    )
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
        tm=tm, game_state=gs, save_path=save_path,
    )
    session._companion_configs = selected_configs
    return session


async def _build_continue_session(save_path: str) -> Session | None:
    saved = load_save(save_path)
    if not saved:
        return None

    gs = GameState(
        scene=saved["scene"],
        total_cost=saved["total_cost"],
        tutorial_seen=saved.get("tutorial_seen", True),
    )
    gs.initiative_order = saved.get("initiative_order", [])
    from engine.characters import Character as _Char
    for name, cdata in saved["characters"].items():
        gs.characters[name] = _Char.from_dict(cdata)

    campaign_path = _DUNGEON_ROOT / "campaigns" / "default.txt"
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

    participant_list: list = []
    human_p = ParticipantAgent(
        character=player, model="sonnet", is_human=True,
        other_names=[n for n in all_names if n != player.name],
    )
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
        tm=tm, game_state=gs, save_path=save_path,
    )
    session._companion_configs = companion_configs
    return session


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()

    save_exists = Path(SAVE_PATH).exists()
    await ws.send_text(json.dumps({"type": "init", "save_exists": save_exists}))

    try:
        raw = await ws.receive_text()
        msg = json.loads(raw)
    except (WebSocketDisconnect, Exception) as e:
        return

    msg_type = msg.get("type")

    try:
        if msg_type == "new_game":
            companion_count = int(msg.get("companions", 2))
            session = await _build_new_game_session(SAVE_PATH, companion_count)
        elif msg_type == "continue":
            session = await _build_continue_session(SAVE_PATH)
            if session is None:
                await ws.send_text(json.dumps({
                    "type": "error",
                    "message": "No save file found or save is corrupted.",
                }))
                return
        else:
            await ws.send_text(json.dumps({
                "type": "error",
                "message": f"Unknown startup message type: {msg_type}",
            }))
            return
    except Exception as e:
        await ws.send_text(json.dumps({"type": "error", "message": str(e)}))
        return

    bridge = GameSession(ws)
    try:
        await bridge.run_session(session)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await ws.send_text(json.dumps({"type": "error", "message": str(e)}))
        except Exception:
            pass
