import React from 'react'
import { useGameSocket } from './hooks/useGameSocket'
import TitleScreen from './components/TitleScreen'
import GameScreen from './components/GameScreen'

export default function App() {
  const { state, sendNewGame, sendContinue, sendInput, charDelayMs, setCharDelay } = useGameSocket()

  if (state.status === 'connecting') {
    return (
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          height: '100vh',
          flexDirection: 'column',
          gap: '16px',
        }}
      >
        <p className="font-pixel text-dim" style={{ fontSize: '10px' }}>
          CONNECTING...
        </p>
      </div>
    )
  }

  if (state.status === 'error') {
    return (
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          height: '100vh',
          flexDirection: 'column',
          gap: '16px',
          padding: '32px',
        }}
      >
        <p className="font-pixel text-red" style={{ fontSize: '10px', textAlign: 'center' }}>
          CONNECTION ERROR
        </p>
        <p className="text-dim" style={{ textAlign: 'center', maxWidth: '400px' }}>
          {state.error}
        </p>
        <button className="nes-btn is-error" onClick={() => window.location.reload()}>
          RETRY
        </button>
      </div>
    )
  }

  if (state.status === 'title') {
    return (
      <TitleScreen
        saveExists={state.saveExists}
        onNewGame={sendNewGame}
        onContinue={sendContinue}
      />
    )
  }

  if (state.status === 'loading') {
    return (
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          height: '100vh',
          flexDirection: 'column',
          gap: '24px',
        }}
      >
        <i
          className="ra ra-fairy-wand text-green"
          style={{ fontSize: '48px' }}
        />
        <p className="font-pixel text-green" style={{ fontSize: '10px' }}>
          CONJURING YOUR ADVENTURE...
        </p>
        <p className="text-dim" style={{ fontSize: '18px' }}>
          Building companions, rolling stats, preparing the vault...
        </p>
      </div>
    )
  }

  if (state.status === 'game_over') {
    return (
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          height: '100vh',
          flexDirection: 'column',
          gap: '24px',
        }}
      >
        <i className="ra ra-skull text-red" style={{ fontSize: '64px' }} />
        <p className="font-pixel text-red" style={{ fontSize: '12px' }}>
          THE VAULT CLAIMS ANOTHER
        </p>
        <p className="text-dim" style={{ fontSize: '20px' }}>
          The darkness descends further...
        </p>
        <button className="nes-btn is-primary" onClick={() => window.location.reload()}>
          PLAY AGAIN
        </button>
      </div>
    )
  }

  // status === 'playing'
  return (
    <GameScreen
      state={state}
      sendInput={sendInput}
      charDelayMs={charDelayMs}
      setCharDelay={setCharDelay}
    />
  )
}
