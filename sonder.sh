#!/usr/bin/env bash
set -e

DUNGEON_ROOT="$(cd "$(dirname "$0")" && pwd)"

DEV_MODE=0
for arg in "$@"; do
  [[ "$arg" == "--dev" ]] && DEV_MODE=1
done

# Colours
C_RESET='\033[0m'
C_BACK='\033[0;36m'   # cyan  — backend
C_FRONT='\033[0;35m'  # magenta — frontend
C_DIM='\033[2m'
C_BOLD='\033[1m'

label_pipe() {
  local label="$1"
  local colour="$2"
  while IFS= read -r line; do
    printf "${colour}${C_BOLD}[${label}]${C_RESET} %s\n" "$line"
  done
}

cleanup() {
  echo -e "\n${C_DIM}Shutting down...${C_RESET}"
  kill "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null
  wait "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null
  exit 0
}
trap cleanup INT TERM

# Kill anything already on these ports
kill_port() {
  local port="$1"
  if fuser -k "${port}/tcp" 2>/dev/null; then
    echo -e "${C_DIM}Killed process on port ${port}${C_RESET}"
    sleep 1
  fi
}
kill_port 8000
kill_port 5173

# Start backend
if [[ "$DEV_MODE" == "1" ]]; then
  echo -e "${C_DIM}DEV MODE enabled${C_RESET}"
  export DEV_CHEAT_INITIATIVE=1
fi
cd "$DUNGEON_ROOT"
uvicorn server.main:app --reload --host 0.0.0.0 --port 8000 2>&1 | label_pipe "Backend " "$C_BACK" &
BACKEND_PID=$!

# Start frontend
cd "$DUNGEON_ROOT/web"
npm run dev -- --port 5173 2>&1 | label_pipe "Frontend" "$C_FRONT" &
FRONTEND_PID=$!

LATEST_LOG=$(ls -t "$DUNGEON_ROOT/logs/"*.log 2>/dev/null | head -1)
TAILSCALE_IP=$(tailscale ip -4 2>/dev/null | head -1)

echo -e "${C_DIM}Both servers started. Ctrl+C to stop.${C_RESET}"
echo -e "${C_DIM}Local:     http://localhost:5173${C_RESET}"
if [[ -n "$TAILSCALE_IP" ]]; then
  echo -e "${C_DIM}Tailscale: http://${TAILSCALE_IP}:5173${C_RESET}"
fi
if [[ -n "$LATEST_LOG" ]]; then
  echo -e "${C_DIM}Log:       tail -f ${LATEST_LOG}${C_RESET}"
fi

wait "$BACKEND_PID" "$FRONTEND_PID"
