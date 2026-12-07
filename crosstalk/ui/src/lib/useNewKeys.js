import { useEffect, useState } from 'react'

// Matches the length of the new-row animation in index.css.
const HIGHLIGHT_MS = 2500
const NONE = new Set()

// The keys that appeared after the first load, for a short highlight.
// Pass null until the data has loaded, so the first list is not highlighted.
export function useNewKeys(keys) {
  const [seen, setSeen] = useState(null)
  const [fresh, setFresh] = useState(NONE)

  // State is adjusted while rendering, so a new row is highlighted from its first frame.
  if (keys && (seen === null || keys.some((key) => !seen.has(key)))) {
    setSeen(new Set([...(seen ?? []), ...keys]))
    if (seen !== null) setFresh(new Set([...fresh, ...keys.filter((key) => !seen.has(key))]))
  }

  useEffect(() => {
    if (fresh.size === 0) return undefined
    const timer = setTimeout(() => setFresh(NONE), HIGHLIGHT_MS)
    return () => clearTimeout(timer)
  }, [fresh])

  return fresh
}
