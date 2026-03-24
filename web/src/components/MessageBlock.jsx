import React from 'react'

const COLOUR_VAR = {
  green: 'var(--green)',
  gold:  'var(--gold)',
  cyan:  'var(--cyan)',
  red:   'var(--red)',
  yellow: 'var(--gold)',
}

function speakerIcon(speaker) {
  const s = (speaker || '').toLowerCase()
  if (s === 'dungeon master' || s === 'dm') return 'ra-fairy-wand'
  if (s.includes('companion') || s === 'ai') return 'ra-knight-helmet'
  // Heuristic: green = DM, cyan = companion, gold = player
  return 'ra-sword'
}

function colourForSpeaker(colour) {
  return COLOUR_VAR[colour] || 'var(--text)'
}

// ── Speech block ─────────────────────────────────────────────────────────────
function SpeechBlock({ msg, isLive }) {
  const accent = colourForSpeaker(msg.colour)
  const icon = speakerIcon(msg.speaker)

  // Determine icon more accurately from colour
  let iconClass = 'ra-scroll-unfurled'
  if (msg.colour === 'green') iconClass = 'ra-scroll-unfurled'
  else if (msg.colour === 'gold' || msg.colour === 'yellow') iconClass = 'ra-sword'
  else if (msg.colour === 'cyan') iconClass = 'ra-knight-helmet'

  const displayLines = isLive ? msg.lines : msg.lines

  return (
    <div
      style={{
        marginBottom: '16px',
        borderLeft: `3px solid ${accent}`,
        paddingLeft: '12px',
      }}
    >
      {/* Speaker header */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '8px',
          marginBottom: '4px',
        }}
      >
        <i
          className={`ra ${iconClass}`}
          style={{ color: accent, fontSize: '16px' }}
        />
        <span
          className="font-pixel"
          style={{
            color: accent,
            fontSize: '9px',
            letterSpacing: '1px',
          }}
        >
          {msg.speaker}
        </span>
      </div>

      {/* Message body */}
      <div
        style={{
          fontFamily: "'VT323', monospace",
          fontSize: '22px',
          lineHeight: 1.3,
          color: 'var(--text)',
        }}
      >
        {displayLines.map((line, i) => (
          <div key={i} style={{ minHeight: '1em' }}>
            {line || '\u00A0'}
          </div>
        ))}
        {/* Live streaming line with blinking cursor */}
        {isLive && (
          <div style={{ minHeight: '1em' }}>
            {msg.streamLine}
            <span className="blink-cursor" style={{ color: accent }}>
              &#x258C;
            </span>
          </div>
        )}
      </div>

      {/* Footer: latency + cost (completed messages only) */}
      {!isLive && (msg.latency_ms !== undefined) && (
        <div
          className="text-dim font-mono"
          style={{ fontSize: '15px', marginTop: '4px' }}
        >
          {msg.latency_ms > 0 && `${Math.round(msg.latency_ms)}ms`}
          {msg.latency_ms > 0 && msg.cost_usd > 0 && ' \u00B7 '}
          {msg.cost_usd > 0 && `$${msg.cost_usd.toFixed(5)}`}
        </div>
      )}
    </div>
  )
}

// ── Action result block ───────────────────────────────────────────────────────
function ActionResultBlock({ msg }) {
  // actor="Enemy" means DM-classified damage; otherwise engine-rolled PC attack
  const isEnemyDamage = msg.actor === 'Enemy'
  const accent = isEnemyDamage ? 'var(--red)' : (msg.hit ? 'var(--green)' : 'var(--text-dim)')
  const icon = isEnemyDamage ? 'ra-skull' : 'ra-crossed-swords'

  return (
    <div
      style={{
        marginBottom: '12px',
        padding: '8px 12px',
        background: isEnemyDamage ? 'rgba(180,30,30,0.12)' : 'rgba(0,0,0,0.3)',
        borderLeft: `3px solid ${accent}`,
        display: 'flex',
        alignItems: 'flex-start',
        gap: '10px',
      }}
    >
      <i
        className={`ra ${icon}`}
        style={{ color: accent, fontSize: '18px', flexShrink: 0, marginTop: '2px' }}
      />
      <span
        style={{
          fontFamily: "'VT323', monospace",
          fontSize: '20px',
          color: accent,
          lineHeight: 1.3,
        }}
      >
        {msg.description}
      </span>
    </div>
  )
}

// ── TM note block ─────────────────────────────────────────────────────────────
function TmNoteBlock({ msg }) {
  return (
    <div
      style={{
        fontFamily: "'VT323', monospace",
        fontSize: '16px',
        color: 'var(--text-dim)',
        opacity: 0.5,
        padding: '0 0 10px 12px',
        lineHeight: 1.2,
      }}
    >
      ─ {msg.text}
    </div>
  )
}

// ── Main export ───────────────────────────────────────────────────────────────
export default function MessageBlock({ msg, isLive }) {
  if (msg.type === 'action_result') {
    return <ActionResultBlock msg={msg} />
  }
  if (msg.type === 'tm_note') {
    return <TmNoteBlock msg={msg} />
  }
  return <SpeechBlock msg={msg} isLive={isLive} />
}
