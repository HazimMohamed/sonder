import React, { useState } from 'react'

const PRESETS = [
  { label: 'INSTANT', ms: 0 },
  { label: 'FAST', ms: 15 },
  { label: 'NORMAL', ms: 35 },
  { label: 'SLOW', ms: 65 },
  { label: 'DRAMATIC', ms: 100 },
]

export default function SettingsModal({ charDelayMs, onChangeDelay, onClose }) {
  const [delay, setDelay] = useState(charDelayMs)

  function handleSlider(e) {
    const ms = parseInt(e.target.value, 10)
    setDelay(ms)
    onChangeDelay(ms)
  }

  function handlePreset(ms) {
    setDelay(ms)
    onChangeDelay(ms)
  }

  return (
    <div
      onClick={onClose}
      style={{
        position: 'fixed',
        inset: 0,
        background: 'rgba(0,0,0,0.75)',
        zIndex: 200,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="nes-container with-title"
        style={{ width: '420px', maxWidth: '90vw', background: 'var(--bg-panel)' }}
      >
        <p className="title font-pixel" style={{ fontSize: '9px' }}>SETTINGS</p>

        {/* Typing speed */}
        <div style={{ marginBottom: '24px' }}>
          <div
            className="font-pixel text-gold"
            style={{ fontSize: '8px', marginBottom: '16px', letterSpacing: '1px' }}
          >
            TEXT SPEED
          </div>

          {/* Presets */}
          <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap', marginBottom: '16px' }}>
            {PRESETS.map((p) => (
              <button
                key={p.label}
                className={`nes-btn${delay === p.ms ? ' is-primary' : ''}`}
                onClick={() => handlePreset(p.ms)}
                style={{ fontSize: '12px', fontFamily: "'Press Start 2P', monospace", padding: '6px 10px' }}
              >
                {p.label}
              </button>
            ))}
          </div>

          {/* Slider */}
          <input
            type="range"
            className="nes-range"
            min={0}
            max={100}
            step={5}
            value={delay}
            onChange={handleSlider}
            style={{ width: '100%' }}
          />
          <div
            className="font-mono text-dim"
            style={{ fontSize: '16px', textAlign: 'center', marginTop: '6px' }}
          >
            {delay === 0 ? 'Instant' : `${delay}ms per character`}
          </div>
        </div>

        {/* Close */}
        <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
          <button className="nes-btn" onClick={onClose} style={{ fontSize: '12px', fontFamily: "'Press Start 2P', monospace" }}>
            CLOSE
          </button>
        </div>
      </div>
    </div>
  )
}
