# Sonder — WebSocket Server

FastAPI WebSocket bridge between the Sonder engine and the React frontend.

## Setup

### Server dependencies

From the sonder-engine root directory:

```
pip install fastapi "uvicorn[standard]"
```

### Run server

From the sonder-engine root directory:

```
uvicorn server.main:app --reload --port 8000
```

### Run frontend

In a separate terminal:

```
cd web
npm install
npm run dev
```

Open http://localhost:5173

## WebSocket protocol

### Server → Client

```json
{"type": "init", "save_exists": true}
{"type": "speak_start", "speaker": "Dungeon Master", "colour": "green"}
{"type": "token", "char": "T"}
{"type": "speak_end", "speaker": "Dungeon Master", "latency_ms": 1234, "cost_usd": 0.005, "text": "full text"}
{"type": "state_update", "game_state": {...}}
{"type": "action_result", "actor": "...", "target": "...", "roll": 15, "hit": true, "damage": 8, "description": "..."}
{"type": "await_input", "suggestions": ["...", "...", "..."]}
{"type": "game_over"}
{"type": "error", "message": "..."}
```

### Client → Server

```json
{"type": "new_game"}
{"type": "continue"}
{"type": "human_input", "utterance": "I attack the goblin"}
```
