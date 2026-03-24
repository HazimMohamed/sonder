import React, { useState } from 'react'

const COMPANION_OPTIONS = [
  { count: 0, label: 'SOLO',   desc: 'You alone in the dark.' },
  { count: 1, label: '1',      desc: 'One companion at your side.' },
  { count: 2, label: '2',      desc: 'A small but capable party.' },
  { count: 3, label: '3',      desc: 'Full party. More voices, more chaos.' },
]

function PartyPreview({ count }) {
  const icons = ['ra-knight-helmet', 'ra-hood', 'ra-wizard-staff']
  return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '16px', height: '48px' }}>
      <i className="ra ra-sword text-gold" style={{ fontSize: '28px' }} />
      {icons.slice(0, count).map((icon, i) => (
        <i key={i} className={`ra ${icon} text-cyan`} style={{ fontSize: '24px' }} />
      ))}
    </div>
  )
}

export default function NewGameModal({ onStart, onClose }) {
  const [companions, setCompanions] = useState(2)

  const selected = COMPANION_OPTIONS.find(o => o.count === companions)

  return (
    <div
      onClick={onClose}
      style={{
        position: 'fixed',
        inset: 0,
        background: 'rgba(0,0,0,0.85)',
        zIndex: 200,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      <div
        onClick={e => e.stopPropagation()}
        className="nes-container with-title"
        style={{ width: '460px', maxWidth: '92vw', background: 'var(--bg-panel)' }}
      >
        <p className="title font-pixel" style={{ fontSize: '9px' }}>NEW GAME</p>

        {/* Party preview */}
        <div style={{ marginBottom: '24px', textAlign: 'center' }}>
          <PartyPreview count={companions} />
          <p className="text-dim font-mono" style={{ fontSize: '16px', marginTop: '8px' }}>
            {selected.desc}
          </p>
        </div>

        {/* Companion count */}
        <div style={{ marginBottom: '28px' }}>
          <div className="font-pixel text-gold" style={{ fontSize: '8px', marginBottom: '12px', letterSpacing: '1px' }}>
            COMPANIONS
          </div>
          <div style={{ display: 'flex', gap: '8px' }}>
            {COMPANION_OPTIONS.map(o => (
              <button
                key={o.count}
                className={`nes-btn${companions === o.count ? ' is-primary' : ''}`}
                onClick={() => setCompanions(o.count)}
                style={{ flex: 1, fontFamily: "'Press Start 2P', monospace", fontSize: '11px', padding: '8px 4px' }}
              >
                {o.label}
              </button>
            ))}
          </div>
        </div>

        {/* Actions */}
        <div style={{ display: 'flex', gap: '10px', justifyContent: 'flex-end' }}>
          <button
            className="nes-btn"
            onClick={onClose}
            style={{ fontFamily: "'Press Start 2P', monospace", fontSize: '11px' }}
          >
            BACK
          </button>
          <button
            className="nes-btn is-primary"
            onClick={() => onStart({ companions })}
            style={{ fontFamily: "'Press Start 2P', monospace", fontSize: '11px' }}
          >
            <i className="ra ra-dungeon-gate" style={{ marginRight: '8px' }} />
            ENTER
          </button>
        </div>
      </div>
    </div>
  )
}
