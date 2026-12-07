import { useCallback, useEffect, useState } from 'react'

// How often pages that follow live activity ask the API again.
export const POLL_MS = 3000

// Runs an api function and tracks its state: { data, loading, error, retry }.
// `fn` is called again when `deps` change or when retry() is called.
// Pass fn = null to skip the call (data stays null, loading false).
//
// With { poll: ms } it is also called again in the background, `ms` after each answer.
// A background call never sets `loading` and never drops `data`: if it fails, the last
// data stays and `error` is set until a later call works. Polling pauses while the
// browser tab is hidden, with one call as soon as it is visible again.
export function useApi(fn, deps = [], { poll } = {}) {
  const [attempt, setAttempt] = useState(0)
  const [state, setState] = useState({ data: null, loading: fn != null, error: null })

  useEffect(() => {
    if (fn == null) return undefined
    let cancelled = false
    let running = false
    let timer
    let shown // the data on screen as text, to leave the page alone when nothing changed

    // Old data is dropped on every reload, so a page never shows data for another id.
    setState({ data: null, loading: true, error: null })

    const load = async () => {
      if (running) return
      running = true
      clearTimeout(timer)
      try {
        const data = await fn()
        if (!cancelled) {
          const text = poll ? JSON.stringify(data) : undefined
          const same = poll != null && text === shown
          shown = text
          setState((prev) => {
            if (!same) return { data, loading: false, error: null }
            return prev.error ? { ...prev, error: null } : prev
          })
        }
      } catch (error) {
        if (!cancelled) {
          // Returning `prev` for a repeated failure avoids a re-render every few seconds.
          setState((prev) => (prev.error ? prev : { data: prev.data, loading: false, error }))
        }
      }
      running = false
      if (!cancelled && poll && !document.hidden) timer = setTimeout(load, poll)
    }

    const onVisibilityChange = () => {
      if (document.hidden) clearTimeout(timer)
      else load()
    }
    if (poll) document.addEventListener('visibilitychange', onVisibilityChange)
    load()

    return () => {
      cancelled = true
      clearTimeout(timer)
      document.removeEventListener('visibilitychange', onVisibilityChange)
    }
    // `fn` is a new closure on every render, so only the caller's `deps` decide when to re-run.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, attempt])

  const retry = useCallback(() => setAttempt((n) => n + 1), [])
  return { ...state, retry }
}
