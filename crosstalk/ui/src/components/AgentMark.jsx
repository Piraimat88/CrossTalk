// A small identity per agent: a shape and a colour picked from the name, so the same agent
// looks the same everywhere. Red and orange are left to the severity stamps.
const MARKS = [
  { color: '#444B55', shape: <circle cx="8" cy="8" r="5" /> },
  { color: '#1F4E79', shape: <rect x="3.5" y="3.5" width="9" height="9" /> },
  { color: '#3F6B35', shape: <path d="M8 2.5 14 13H2Z" /> },
  { color: '#6B3A6E', shape: <path d="M8 2 14 8 8 14 2 8Z" /> },
  { color: '#0F6B6B', shape: <path d="M8 2l5.2 3v6L8 14l-5.2-3V5Z" /> },
  { color: '#7A4B12', shape: <path d="M6 2h4v4h4v4h-4v4H6v-4H2V6h4Z" /> },
]

const pick = (name) => {
  let hash = 0
  for (const char of name) hash = (hash * 31 + char.charCodeAt(0)) >>> 0
  return MARKS[hash % MARKS.length]
}

// Without a name (an unidentified agent) it shows a "?".
export default function AgentMark({ name, size = 18 }) {
  const mark = name && name !== 'Unknown agent' ? pick(name) : null
  return (
    <span
      aria-hidden="true"
      className={`flex shrink-0 items-center justify-center border font-mono font-bold leading-none ${
        mark ? 'border-transparent text-sheet' : 'border-dashed border-muted text-muted'
      }`}
      style={{ width: size, height: size, backgroundColor: mark?.color, fontSize: size * 0.6 }}
    >
      {mark ? (
        <svg width={size * 0.75} height={size * 0.75} viewBox="0 0 16 16" fill="currentColor">
          {mark.shape}
        </svg>
      ) : (
        '?'
      )}
    </span>
  )
}
