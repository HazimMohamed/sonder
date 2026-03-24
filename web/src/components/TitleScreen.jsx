import React, { useState } from 'react'
import NewGameModal from './NewGameModal'

export default function TitleScreen({ saveExists, onNewGame, onContinue }) {
  const [showNewGame, setShowNewGame] = useState(false)
  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        height: '100vh',
        background: 'var(--bg)',
        gap: '0',
        position: 'relative',
        overflow: 'hidden',
      }}
    >
      {/* Scanline overlay */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          backgroundImage:
            'repeating-linear-gradient(0deg, transparent, transparent 2px, rgba(0,0,0,0.15) 2px, rgba(0,0,0,0.15) 4px)',
          pointerEvents: 'none',
          zIndex: 0,
        }}
      />

      {/* Main content */}
      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: '32px',
          zIndex: 1,
          maxWidth: '700px',
          padding: '32px',
          width: '100%',
        }}
      >
        {/* Sword icons + title row */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '24px',
          }}
        >
          <i
            className="ra ra-sword text-gold"
            style={{ fontSize: '36px', transform: 'scaleX(-1)' }}
          />
          <div style={{ textAlign: 'center' }}>
            <h1
              className="font-pixel text-gold"
              style={{
                fontSize: 'clamp(12px, 2.5vw, 20px)',
                lineHeight: 1.6,
                margin: 0,
                textShadow: '2px 2px 0 #7c5a00, 4px 4px 0 rgba(0,0,0,0.5)',
                letterSpacing: '2px',
              }}
            >
              THE SUNKEN
              <br />
              VAULT
            </h1>
          </div>
          <i
            className="ra ra-sword text-gold"
            style={{ fontSize: '36px' }}
          />
        </div>

        {/* Subtitle */}
        <p
          className="font-pixel text-dim"
          style={{
            fontSize: '8px',
            letterSpacing: '3px',
            margin: 0,
            textAlign: 'center',
          }}
        >
          AN AI DUNGEON ADVENTURE
        </p>

        {/* Divider */}
        <div
          style={{
            width: '100%',
            height: '2px',
            background: 'linear-gradient(to right, transparent, var(--border), transparent)',
          }}
        />

        {/* Menu container */}
        <div className="nes-container" style={{ width: '100%', maxWidth: '400px' }}>
          <div
            style={{
              display: 'flex',
              flexDirection: 'column',
              gap: '16px',
              alignItems: 'stretch',
            }}
          >
            <button
              className="nes-btn is-primary"
              onClick={() => setShowNewGame(true)}
              style={{ width: '100%', padding: '16px 8px' }}
            >
              <i className="ra ra-sword" style={{ marginRight: '10px' }} />
              NEW GAME
            </button>

            <button
              className={`nes-btn${saveExists ? '' : ' is-disabled'}`}
              onClick={saveExists ? onContinue : undefined}
              disabled={!saveExists}
              style={{ width: '100%', padding: '16px 8px' }}
            >
              <i className="ra ra-book" style={{ marginRight: '10px' }} />
              CONTINUE
            </button>

            {!saveExists && (
              <p
                className="text-dim font-mono"
                style={{
                  fontSize: '16px',
                  textAlign: 'center',
                  margin: 0,
                }}
              >
                No save file found.
              </p>
            )}
          </div>
        </div>

        {/* Blinking select indicator */}
        <div
          className="blink-select text-dim font-pixel"
          style={{ fontSize: '9px', letterSpacing: '4px', marginTop: '8px' }}
        >
          ▼ SELECT ▼
        </div>

        {/* Flavor text */}
        <p
          className="text-dim font-mono"
          style={{
            fontSize: '18px',
            textAlign: 'center',
            maxWidth: '500px',
            lineHeight: 1.5,
            margin: 0,
          }}
        >
          Somewhere beneath the sunken city, ancient gold waits
          behind iron doors rusted shut for a thousand years.
        </p>
      </div>

      {showNewGame && (
        <NewGameModal
          onStart={(cfg) => { setShowNewGame(false); onNewGame(cfg) }}
          onClose={() => setShowNewGame(false)}
        />
      )}
    </div>
  )
}
