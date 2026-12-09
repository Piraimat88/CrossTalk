import { useState } from 'react'

// The item to show in the detail panel: the requested one (from ?id=), otherwise the one
// already shown, otherwise `pickDefault(items)`. So when newer items arrive, the panel
// does not jump to another one.
export function useStickySelection(items, requestedId, idKey, pickDefault) {
  const [shownId, setShownId] = useState(null)
  const selected =
    items.find((item) => item[idKey] === requestedId) ??
    items.find((item) => item[idKey] === shownId) ??
    pickDefault?.(items) ??
    items[0]

  if (selected && selected[idKey] !== shownId) setShownId(selected[idKey])
  return selected
}
