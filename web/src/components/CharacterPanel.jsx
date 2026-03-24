import React from 'react'

function hpColour(hp, maxHp) {
  if (maxHp === 0) return 'is-success'
  const ratio = hp / maxHp
  if (ratio > 0.5) return 'is-success'
  if (ratio > 0.25) return 'is-warning'
  return 'is-error'
}

function CharacterCard({ char, isPlayer, gameState }) {
  const nameColour = isPlayer ? 'var(--gold)' : 'var(--cyan)'
  const hpClass = hpColour(char.hp, char.max_hp)
  const conditions = char.conditions || []

  const isActiveTurnHolder = gameState?.active_turn_holder === char.name
  const isSpeaking = gameState?.current_speaker === char.name
  const hasActed = (gameState?.acted_this_round || []).includes(char.name)

  const turnIcon = hasActed ? '✓' : isActiveTurnHolder ? '▶' : '○'
  const turnColour = isActiveTurnHolder && !hasActed ? 'var(--green)' : 'var(--text-dim)'

  return (
    <div
      style={{
        marginBottom: '16px',
        paddingBottom: '16px',
        borderBottom: '1px solid var(--border)',
        opacity: hasActed && !isActiveTurnHolder ? 0.6 : 1,
      }}
    >
      {/* Name + turn indicator */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '6px',
          marginBottom: '4px',
        }}
      >
        <span
          className="font-mono"
          style={{ color: turnColour, fontSize: '16px', flexShrink: 0, width: '14px' }}
        >
          {turnIcon}
        </span>
        <span
          className="font-pixel"
          style={{
            color: nameColour,
            fontSize: '9px',
            overflow: 'hidden',
            textOverflow: 'ellipsis',
            whiteSpace: 'nowrap',
          }}
        >
          {char.name}
        </span>
        {isSpeaking && !isActiveTurnHolder && (
          <span className="text-dim font-mono" style={{ fontSize: '14px' }}>
            ↩
          </span>
        )}
      </div>

      {/* Race + Class */}
      <div
        className="text-dim font-mono"
        style={{ fontSize: '16px', marginBottom: '8px', paddingLeft: '20px' }}
      >
        {char.race} {char.cls}
      </div>

      {/* HP Bar */}
      <div style={{ marginBottom: '4px', paddingLeft: '20px', paddingRight: '28px' }}>
        <div
          className="font-mono text-dim"
          style={{ fontSize: '15px', marginBottom: '2px' }}
        >
          HP {char.hp}/{char.max_hp}  AC {char.ac}
        </div>
        <progress
          className={`nes-progress ${hpClass}`}
          value={Math.max(0, char.hp)}
          max={Math.max(1, char.max_hp)}
          style={{ width: '100%' }}
        />
      </div>

      {/* Equipment */}
      {char.equipment && (
        <div
          className="font-mono text-dim"
          style={{ fontSize: '15px', lineHeight: 1.4, marginTop: '6px', paddingLeft: '20px' }}
        >
          {char.equipment.weapon && (
            <div>
              <i className="ra ra-sword" style={{ marginRight: '5px', fontSize: '13px', color: 'var(--gold)' }} />
              {char.equipment.weapon.name}
              {char.equipment.weapon.damage_die > 0 && (
                <span className="text-dim"> (d{char.equipment.weapon.damage_die})</span>
              )}
            </div>
          )}
          {char.equipment.armor && (
            <div>
              <i className="ra ra-shield" style={{ marginRight: '5px', fontSize: '13px', color: 'var(--cyan)' }} />
              {char.equipment.armor.name}
            </div>
          )}
          {char.equipment.offhand && (
            <div>
              <i className="ra ra-wooden-sign" style={{ marginRight: '5px', fontSize: '13px', color: 'var(--text-dim)' }} />
              {char.equipment.offhand.name}
            </div>
          )}
        </div>
      )}

      {/* Conditions */}
      {conditions.length > 0 && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px', marginTop: '6px', paddingLeft: '20px' }}>
          {conditions.map((cond) => (
            <span
              key={cond}
              className="font-pixel"
              style={{
                fontSize: '7px',
                background: 'var(--red)',
                color: '#fff',
                padding: '2px 5px',
                borderRadius: '2px',
              }}
            >
              {cond}
            </span>
          ))}
        </div>
      )}
    </div>
  )
}

export default function CharacterPanel({ gameState, onOpenSettings }) {
  if (!gameState) {
    return (
      <div
        className="nes-container"
        style={{ height: '100%', color: 'var(--text-dim)' }}
      >
        <p className="font-mono text-dim" style={{ fontSize: '18px' }}>
          Awaiting party data...
        </p>
      </div>
    )
  }

  const allChars = gameState.characters || {}
  const order = gameState.initiative_order || []
  const chars = order.length > 0
    ? order.map(name => allChars[name]).filter(Boolean)
    : Object.values(allChars)
  const playerName = chars.length > 0 ? chars[0].name : null

  return (
    <div
      className="nes-container"
      style={{
        height: '100%',
        overflowY: 'auto',
        padding: '10px 12px',
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      {/* Party header */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: '12px',
          borderBottom: '1px solid var(--border)',
          paddingBottom: '8px',
        }}
      >
        <span className="font-pixel text-dim" style={{ fontSize: '8px', letterSpacing: '2px' }}>PARTY</span>
        <button
          onClick={onOpenSettings}
          style={{
            background: 'none',
            border: 'none',
            cursor: 'pointer',
            color: 'var(--text-dim)',
            fontSize: '18px',
            lineHeight: 1,
            padding: '0 2px',
          }}
          title="Settings"
        >
          ⚙
        </button>
      </div>

      {/* Character cards */}
      {chars.map((char) => (
        <CharacterCard
          key={char.name}
          char={char}
          isPlayer={char.name === playerName}
          gameState={gameState}
        />
      ))}

      {/* Spacer */}
      <div style={{ flex: 1 }} />

      {/* Total cost */}
      {gameState.total_cost > 0 && (
        <div
          className="text-dim font-mono"
          style={{
            fontSize: '14px',
            borderTop: '1px solid var(--border)',
            paddingTop: '8px',
            marginTop: '8px',
          }}
        >
          <i className="ra ra-gold-bar" style={{ marginRight: '5px' }} />
          Session cost: ${gameState.total_cost.toFixed(4)}
        </div>
      )}
    </div>
  )
}
