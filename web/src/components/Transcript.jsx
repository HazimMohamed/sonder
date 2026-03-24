import React, { useEffect, useRef } from 'react'
import MessageBlock from './MessageBlock'

export default function Transcript({ messages, currentMsg, gameState }) {
  const bottomRef = useRef(null)
  const containerRef = useRef(null)

  // Auto-scroll to bottom whenever messages or streaming content changes
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, currentMsg?.lines, currentMsg?.streamLine])

  const scene = gameState?.scene
  const round = gameState?.round

  return (
    <div
      ref={containerRef}
      className="nes-container"
      style={{
        height: '100%',
        overflowY: 'auto',
        display: 'flex',
        flexDirection: 'column',
        gap: '0',
        padding: '8px 12px',
        position: 'relative',
      }}
    >
      {/* Scene / round indicator */}
      {(scene || round) && (
        <div
          className="text-dim font-pixel"
          style={{
            fontSize: '7px',
            marginBottom: '12px',
            letterSpacing: '2px',
            borderBottom: '1px solid var(--border)',
            paddingBottom: '8px',
          }}
        >
          {scene && `SCENE ${scene}`}
          {scene && round && ' \u00B7 '}
          {round && `ROUND ${round}`}
        </div>
      )}

      {/* Completed messages */}
      {messages.map((msg) => (
        <MessageBlock key={msg.id} msg={msg} isLive={false} />
      ))}

      {/* Live streaming message */}
      {currentMsg && (
        <MessageBlock key={currentMsg.id} msg={currentMsg} isLive={true} />
      )}

      {/* Bottom sentinel for auto-scroll */}
      <div ref={bottomRef} style={{ height: '1px', flexShrink: 0 }} />
    </div>
  )
}
