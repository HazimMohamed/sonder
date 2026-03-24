import { useReducer, useEffect, useRef, useCallback } from 'react'

// ── State shape ──────────────────────────────────────────────────────────────
const initialState = {
  status: 'connecting',   // 'connecting' | 'title' | 'loading' | 'playing' | 'game_over' | 'error'
  saveExists: false,
  messages: [],           // completed MessageBlock objects
  currentMsg: null,       // { id, speaker, colour, lines, streamLine } — live streaming
  gameState: null,        // latest game_state from state_update
  awaitingInput: false,
  suggestions: [],
  error: null,
}

// ── Reducer ──────────────────────────────────────────────────────────────────
function reducer(state, action) {
  switch (action.type) {
    case 'INIT':
      return {
        ...state,
        status: 'title',
        saveExists: action.saveExists,
      }

    case 'LOADING':
      return { ...state, status: 'loading' }

    case 'SPEAK_START': {
      const id = `msg-${Date.now()}-${Math.random().toString(36).slice(2)}`
      return {
        ...state,
        status: 'playing',
        currentMsg: {
          id,
          type: 'speech',
          speaker: action.speaker,
          colour: action.colour,
          lines: [],
          streamLine: '',
        },
      }
    }

    case 'TOKEN': {
      if (!state.currentMsg) return state
      const char = action.char
      if (char === '\n') {
        return {
          ...state,
          currentMsg: {
            ...state.currentMsg,
            lines: [...state.currentMsg.lines, state.currentMsg.streamLine],
            streamLine: '',
          },
        }
      }
      return {
        ...state,
        currentMsg: {
          ...state.currentMsg,
          streamLine: state.currentMsg.streamLine + char,
        },
      }
    }

    case 'SPEAK_END': {
      if (!state.currentMsg) return state
      // Flush any remaining streamLine
      const finalLines = [...state.currentMsg.lines]
      if (state.currentMsg.streamLine) {
        finalLines.push(state.currentMsg.streamLine)
      }
      const completedMsg = {
        ...state.currentMsg,
        lines: finalLines,
        streamLine: '',
        latency_ms: action.latency_ms,
        cost_usd: action.cost_usd,
      }
      return {
        ...state,
        messages: [...state.messages, completedMsg],
        currentMsg: null,
      }
    }

    case 'STATE_UPDATE':
      return { ...state, gameState: action.gameState }

    case 'ACTION_RESULT': {
      const id = `ar-${Date.now()}-${Math.random().toString(36).slice(2)}`
      const arMsg = {
        id,
        type: 'action_result',
        actor: action.actor,
        target: action.target,
        roll: action.roll,
        hit: action.hit,
        damage: action.damage,
        description: action.description,
        colour: action.hit ? 'green' : 'red',
      }
      return {
        ...state,
        messages: [...state.messages, arMsg],
      }
    }

    case 'TM_NOTE': {
      const id = `tm-${Date.now()}-${Math.random().toString(36).slice(2)}`
      return {
        ...state,
        messages: [...state.messages, { id, type: 'tm_note', text: action.text }],
      }
    }

    case 'AWAIT_INPUT':
      return {
        ...state,
        awaitingInput: true,
        suggestions: action.suggestions,
      }

    case 'INPUT_SENT':
      return {
        ...state,
        awaitingInput: false,
        suggestions: [],
      }

    case 'GAME_OVER':
      return { ...state, status: 'game_over' }

    case 'ERROR':
      return { ...state, status: 'error', error: action.message }

    default:
      return state
  }
}

const LS_DELAY_KEY = 'dungeon_char_delay_ms'
const DEFAULT_DELAY_MS = 35

function loadCharDelay() {
  const stored = localStorage.getItem(LS_DELAY_KEY)
  return stored !== null ? parseInt(stored, 10) : DEFAULT_DELAY_MS
}

// ── Hook ─────────────────────────────────────────────────────────────────────
export function useGameSocket() {
  const [state, dispatch] = useReducer(reducer, initialState)
  const wsRef = useRef(null)

  // ── Token buffer — drains at charDelayMs per character ───────────────────
  const charDelayMsRef = useRef(loadCharDelay())
  const bufferRef = useRef([])       // queued dispatch actions
  const drainingRef = useRef(false)
  const drainTimeoutRef = useRef(null)

  const setCharDelay = useCallback((ms) => {
    charDelayMsRef.current = ms
    localStorage.setItem(LS_DELAY_KEY, String(ms))
  }, [])

  const drainNext = useCallback(() => {
    if (bufferRef.current.length === 0) {
      drainingRef.current = false
      return
    }
    const action = bufferRef.current.shift()
    dispatch(action)
    drainTimeoutRef.current = setTimeout(drainNext, charDelayMsRef.current)
  }, [])

  const enqueue = useCallback((action) => {
    bufferRef.current.push(action)
    if (!drainingRef.current) {
      drainingRef.current = true
      drainTimeoutRef.current = setTimeout(drainNext, charDelayMsRef.current)
    }
  }, [drainNext])

  useEffect(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsUrl = `${protocol}//${window.location.host}/ws`
    const ws = new WebSocket(wsUrl)
    wsRef.current = ws

    ws.onmessage = (event) => {
      let msg
      try {
        msg = JSON.parse(event.data)
      } catch {
        return
      }

      switch (msg.type) {
        // Immediate — status/metadata only, never touch messages or currentMsg
        case 'init':
          dispatch({ type: 'INIT', saveExists: msg.save_exists })
          break
        case 'state_update':
          dispatch({ type: 'STATE_UPDATE', gameState: msg.game_state })
          break
        case 'game_over':
          dispatch({ type: 'GAME_OVER' })
          break
        case 'error':
          dispatch({ type: 'ERROR', message: msg.message })
          break

        // Buffered — everything that touches messages or currentMsg must drain in order
        case 'speak_start':
          enqueue({ type: 'SPEAK_START', speaker: msg.speaker, colour: msg.colour })
          break
        case 'token':
          enqueue({ type: 'TOKEN', char: msg.char })
          break
        case 'speak_end':
          enqueue({
            type: 'SPEAK_END',
            speaker: msg.speaker,
            latency_ms: msg.latency_ms,
            cost_usd: msg.cost_usd,
            text: msg.text,
          })
          break
        case 'action_result':
          enqueue({
            type: 'ACTION_RESULT',
            actor: msg.actor, target: msg.target,
            roll: msg.roll, hit: msg.hit,
            damage: msg.damage, description: msg.description,
          })
          break
        case 'tm_note':
          enqueue({ type: 'TM_NOTE', text: msg.text })
          break
        case 'await_input':
          enqueue({ type: 'AWAIT_INPUT', suggestions: msg.suggestions || [] })
          break
      }
    }

    ws.onerror = () => {
      dispatch({ type: 'ERROR', message: 'WebSocket connection error. Is the server running?' })
    }

    ws.onclose = () => {
      if (wsRef.current === ws) wsRef.current = null
    }

    return () => {
      ws.close()
      clearTimeout(drainTimeoutRef.current)
    }
  }, [enqueue])

  const sendNewGame = useCallback((cfg = {}) => {
    dispatch({ type: 'LOADING' })
    wsRef.current?.send(JSON.stringify({ type: 'new_game', companions: cfg.companions ?? 2 }))
  }, [])

  const sendContinue = useCallback(() => {
    dispatch({ type: 'LOADING' })
    wsRef.current?.send(JSON.stringify({ type: 'continue' }))
  }, [])

  const sendInput = useCallback((utterance) => {
    dispatch({ type: 'INPUT_SENT' })
    wsRef.current?.send(JSON.stringify({ type: 'human_input', utterance }))
  }, [])

  return { state, sendNewGame, sendContinue, sendInput, charDelayMs: charDelayMsRef.current, setCharDelay }
}
