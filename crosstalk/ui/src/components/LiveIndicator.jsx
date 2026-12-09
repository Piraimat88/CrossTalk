import { useEffect } from 'react'
import { getStatus } from '../api'
import { POLL_MS, useApi } from '../api/useApi'

const STATES = {
  checking: { label: 'Checking…', dot: 'bg-hairline' },
  live: { label: 'Monitoring live', dot: 'bg-stamp-green' },
  idle: { label: 'Idle', dot: 'bg-muted' },
  offline: { label: 'API offline', dot: 'bg-stamp-red' },
}

// The last answer is kept, to show right away if the indicator is mounted again.
let lastState = 'checking'

// Shown in the dark sidebar.
export default function LiveIndicator() {
  const { data, error } = useApi(getStatus, [], { poll: POLL_MS })
  let state = lastState
  if (error) state = 'offline'
  else if (data) state = data.live ? 'live' : 'idle'

  useEffect(() => {
    lastState = state
  }, [state])

  const { label, dot } = STATES[state]
  return (
    <span
      role="status"
      className="flex items-center gap-2 text-[13px] text-sheet"
    >
      <span className="relative flex h-2 w-2">
        {state === 'live' && (
          <span className={`absolute inset-0 rounded-full motion-safe:animate-pulse-ring ${dot}`} />
        )}
        <span className={`relative h-2 w-2 rounded-full ${dot}`} />
      </span>
      {label}
    </span>
  )
}
