import { useEffect } from 'react'
import { getStatus } from '../api'
import { POLL_MS, useApi } from '../api/useApi'

const STATES = {
  checking: { label: 'Checking…', dot: 'bg-gray-300' },
  live: { label: 'Monitoring live', dot: 'bg-green-500' },
  idle: { label: 'Idle', dot: 'bg-gray-400' },
  offline: { label: 'API offline', dot: 'bg-red-500' },
}

// Every page has its own badge, so the last answer is kept to show right after a page change.
let lastState = 'checking'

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
      className="flex items-center gap-2 rounded-full border border-gray-200 px-3.5 py-2 text-[13px] text-ink"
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
