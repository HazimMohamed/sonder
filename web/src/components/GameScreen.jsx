import React, { useState } from 'react'
import Transcript from './Transcript'
import CharacterPanel from './CharacterPanel'
import ActionPicker from './ActionPicker'
import SettingsModal from './SettingsModal'

export default function GameScreen({ state, sendInput, charDelayMs, setCharDelay }) {
  const { messages, currentMsg, gameState, awaitingInput, suggestions } = state
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [panelOpen, setPanelOpen] = useState(false)

  return (
    <div
      className="game-grid"
      style={{
        display: 'grid',
        gridTemplateRows: '1fr auto',
        height: '100vh',
        gap: '8px',
        padding: '8px',
        boxSizing: 'border-box',
        background: 'var(--bg)',
      }}
    >
      {/* Transcript */}
      <div style={{ gridColumn: '1', gridRow: '1', minHeight: 0, display: 'flex', flexDirection: 'column' }}>
        <Transcript messages={messages} currentMsg={currentMsg} gameState={gameState} />
      </div>

      {/* Character panel — hidden on mobile, always visible on wide screens */}
      <div
        style={{
          gridColumn: '2',
          gridRow: '1 / 3',
          minHeight: 0,
          overflowY: 'auto',
          position: 'relative',
        }}
        className="char-panel-desktop"
      >
        <CharacterPanel gameState={gameState} onOpenSettings={() => setSettingsOpen(true)} />
      </div>

      {/* Action picker */}
      <div style={{ gridColumn: '1', gridRow: '2' }}>
        {awaitingInput && (
          <ActionPicker suggestions={suggestions} onSelect={sendInput} />
        )}
      </div>

      {/* Mobile: floating party button */}
      <button
        className="party-fab"
        onClick={() => setPanelOpen(true)}
        title="Party"
      >
        <i className="ra ra-knight-helmet" />
      </button>

      {/* Mobile: slide-in party panel */}
      {panelOpen && (
        <div className="party-drawer-overlay" onClick={() => setPanelOpen(false)}>
          <div className="party-drawer" onClick={e => e.stopPropagation()}>
            <button className="party-drawer-close" onClick={() => setPanelOpen(false)}>✕</button>
            <CharacterPanel
              gameState={gameState}
              onOpenSettings={() => { setPanelOpen(false); setSettingsOpen(true) }}
            />
          </div>
        </div>
      )}

      {settingsOpen && (
        <SettingsModal
          charDelayMs={charDelayMs}
          onChangeDelay={setCharDelay}
          onClose={() => setSettingsOpen(false)}
        />
      )}
    </div>
  )
}
