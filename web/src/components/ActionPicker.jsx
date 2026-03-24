import React, { useState, useRef, useEffect } from 'react'

export default function ActionPicker({ suggestions, onSelect }) {
  const [showCustomInput, setShowCustomInput] = useState(false)
  const [customText, setCustomText] = useState('')
  const inputRef = useRef(null)

  useEffect(() => {
    if (showCustomInput && inputRef.current) {
      inputRef.current.focus()
    }
  }, [showCustomInput])

  function handleSuggestion(text) {
    onSelect(text)
    setShowCustomInput(false)
    setCustomText('')
  }

  function handleCustomSubmit() {
    const trimmed = customText.trim()
    if (!trimmed) return
    onSelect(trimmed)
    setShowCustomInput(false)
    setCustomText('')
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter') {
      handleCustomSubmit()
    }
    if (e.key === 'Escape') {
      setShowCustomInput(false)
      setCustomText('')
    }
  }

  return (
    <div className="nes-container with-title slide-up" style={{ padding: '12px' }}>
      <p className="title font-pixel" style={{ fontSize: '9px' }}>YOUR TURN</p>

      {!showCustomInput ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          {suggestions.map((s, i) => (
            <button
              key={i}
              className="nes-btn picker-btn"
              onClick={() => handleSuggestion(s)}
              style={{ padding: '8px 14px', textAlign: 'left', width: '100%', wordBreak: 'break-word' }}
            >
              {s}
            </button>
          ))}
          <button
            className="nes-btn picker-custom"
            onClick={() => setShowCustomInput(true)}
            style={{ padding: '8px 14px', textAlign: 'left', width: '100%' }}
          >
            <i className="ra ra-quill-ink" style={{ marginRight: '6px' }} />
            TYPE YOUR OWN...
          </button>
        </div>
      ) : (
        <div
          style={{
            display: 'flex',
            gap: '8px',
            alignItems: 'center',
          }}
        >
          <input
            ref={inputRef}
            type="text"
            className="nes-input"
            placeholder="What do you do?"
            value={customText}
            onChange={(e) => setCustomText(e.target.value)}
            onKeyDown={handleKeyDown}
            style={{
              flex: 1,
              fontSize: '20px',
              fontFamily: "'VT323', monospace",
              padding: '6px 10px',
            }}
          />
          <button
            className="nes-btn is-success"
            onClick={handleCustomSubmit}
            disabled={!customText.trim()}
            style={{ flexShrink: 0 }}
          >
            <i className="ra ra-sword" />
          </button>
          <button
            className="nes-btn"
            onClick={() => {
              setShowCustomInput(false)
              setCustomText('')
            }}
            style={{ flexShrink: 0 }}
          >
            <i className="ra ra-arrow-left" />
          </button>
        </div>
      )}
    </div>
  )
}
