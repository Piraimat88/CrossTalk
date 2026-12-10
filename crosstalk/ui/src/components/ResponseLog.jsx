import { formatTime } from '../utils/formatTime'

const describe = (e) =>
  e.action === 'blocked'
    ? `Blocked ${e.operation ?? 'access'}${e.file ? ` of ${e.file}` : ''}`
    : 'Agent quarantined'

// What was done about the case's agents: the quarantine journal, oldest first.
export default function ResponseLog({ entries }) {
  if (entries.length === 0) {
    return <p className="mt-3 text-sm text-muted">No quarantine actions for these agents.</p>
  }
  return (
    <ol className="mt-3 divide-y divide-hairline/50 border-y border-hairline/50">
      {entries.map((e, i) => (
        <li key={`${e.time}-${i}`} className="flex items-baseline gap-3 py-2.5">
          <span className="w-24 shrink-0 whitespace-nowrap text-right font-mono text-[13px] tabular-nums text-muted">
            {formatTime(e.time)}
          </span>
          <span className="min-w-0 flex-1">
            <span className="block font-sans text-sm font-semibold [overflow-wrap:anywhere]">
              {describe(e)}
            </span>
            <span className="block font-mono text-[13px] text-muted">{e.agent}</span>
          </span>
          <span className={`stamp ${e.action === 'blocked' ? 'text-stamp-red' : 'text-ink'}`}>
            {e.action === 'blocked' ? 'Blocked' : 'Quarantine'}
          </span>
        </li>
      ))}
    </ol>
  )
}
