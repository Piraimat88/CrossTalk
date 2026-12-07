import { useLayoutEffect, useRef } from 'react'

// Keeps a scrolled list where the reader left it when new rows are added above.
// Put the returned ref on the scrolling box (with [overflow-anchor:none], so the browser
// does not correct it too) and data-key={key} on each row. `newKeys` is from useNewKeys.
// At the very top nothing is moved, so new rows come into view.
export function useHoldScroll(newKeys) {
  const ref = useRef(null)
  const handled = useRef(new Set())

  useLayoutEffect(() => {
    const box = ref.current
    const added = [...newKeys].filter((key) => !handled.current.has(key))
    handled.current = newKeys
    if (!box || box.scrollTop === 0) return

    for (const key of added) {
      const row = box.querySelector(`[data-key="${key}"]`)
      // offsetTop is measured within the list, which starts at the top of the box.
      if (row && row.offsetTop <= box.scrollTop) box.scrollTop += row.offsetHeight
    }
  }, [newKeys])

  return ref
}
