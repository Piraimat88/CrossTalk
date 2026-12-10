import { motion } from 'motion/react'
import { Link } from 'react-router-dom'
import { getOverview } from '../api'
import { POLL_MS, useApi } from '../api/useApi'
import AgentMark from '../components/AgentMark'
import ErrorState from '../components/ErrorState'
import NewFlash from '../components/NewFlash'
import PageHeader from '../components/PageHeader'
import Panel from '../components/Panel'
import QuarantineStamp from '../components/QuarantineStamp'
import SeverityBadge from '../components/SeverityBadge'
import { Skeleton, SkeletonRows, StatCardSkeleton } from '../components/Skeleton'
import StatCard from '../components/StatCard'
import { caseLabel } from '../data/selectors'
import { formatShortTime, formatTime } from '../utils/formatTime'
import { useItemMotion } from '../lib/motion'
import { shortenPaths } from '../lib/paths'
import { useNewKeys } from '../lib/useNewKeys'

const STAT_COUNT = 4

export default function SystemOverview() {
  const item = useItemMotion()
  const { data, loading, error, retry } = useApi(getOverview, [], { poll: POLL_MS })
  const newAlerts = useNewKeys(data && data.latestAlerts.map((a) => a.detection_id))
  const newCases = useNewKeys(data && data.openCases.map((c) => c.case_id))
  const failed = !data && !loading && error

  // Header line: how many agents, and when one of them was last seen.
  let facts = ''
  if (data) {
    const count = data.agents.length
    const latest = data.agents.map((a) => a.last_seen_at).filter(Boolean).sort().at(-1)
    facts = `${count} ${count === 1 ? 'agent' : 'agents'}`
    if (latest) facts += ` · last event ${formatTime(latest)}`
  }

  // Panel content before data arrives: skeleton rows while loading, retry on error.
  const placeholder = (what, rows) =>
    failed ? (
      <ErrorState what={what} onRetry={retry} />
    ) : (
      <SkeletonRows count={rows}>
        <Skeleton className="h-4 w-3/4" />
      </SkeletonRows>
    )

  // Lists start after the stat cards in the stagger sequence.
  const after = STAT_COUNT

  return (
    <div>
      <PageHeader
        title="System Overview"
        subtitle={facts}
        connectionLost={Boolean(data && error)}
      />

      <div className="space-y-5 px-8 py-6">
        <div aria-label="Case summary" className="flex flex-wrap divide-x divide-hairline border-y-2 border-ink bg-sheet">
          {data
            ? data.stats.map((s, i) => <StatCard key={s.label} index={i} {...s} />)
            : Array.from({ length: STAT_COUNT }, (_, i) => <StatCardSkeleton key={i} still={Boolean(failed)} />)}
        </div>

        <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-[minmax(0,1fr)_440px]">
          <div className="min-w-0 space-y-5">
            <Panel title="Latest alerts" to="/alerts">
              {data ? (
                <ul className="divide-y divide-hairline/50">
                  {data.latestAlerts.length === 0 && (
                    <li className="px-5 py-10 text-center text-sm text-muted">No alerts yet</li>
                  )}
                  {data.latestAlerts.map((a, i) => (
                    <motion.li key={a.detection_id} {...item(after + i)} className="relative">
                      {newAlerts.has(a.detection_id) && <NewFlash />}
                      <Link
                        to={`/alerts?id=${a.detection_id}`}
                        className="flex items-center px-5 py-3.5 text-sm transition-colors duration-150 hover:bg-paper/60"
                      >
                        <span className="min-w-0 flex-1 truncate pr-3 font-sans font-medium" title={a.title}>
                          {shortenPaths(a.title)}
                        </span>
                        <span
                          className="w-36 truncate font-mono text-[13px]"
                          title={a.agents.join(', ')}
                        >
                          {a.agents.join(', ')}
                        </span>
                        <span className="w-20 shrink-0 whitespace-nowrap text-right font-mono text-[13px] tabular-nums text-muted">
                          {formatShortTime(a.detected_at)}
                        </span>
                        <span className="w-24 text-right">
                          <SeverityBadge severity={a.severity} />
                        </span>
                      </Link>
                    </motion.li>
                  ))}
                </ul>
              ) : (
                placeholder('alerts', 5)
              )}
            </Panel>

            <Panel title="Open cases" to="/cases">
              {data ? (
                <ul className="divide-y divide-hairline/50">
                  {data.openCases.length === 0 && (
                    <li className="px-5 py-10 text-center text-sm text-muted">No open cases</li>
                  )}
                  {data.openCases.map((c, i) => (
                    <motion.li key={c.case_id} {...item(after + i)} className="relative">
                      {newCases.has(c.case_id) && <NewFlash />}
                      <Link
                        to={`/cases?id=${c.case_id}`}
                        className="flex items-center gap-4 px-5 py-3.5 text-sm transition-colors duration-150 hover:bg-paper/60"
                      >
                        <span className="w-16 font-mono font-bold">{caseLabel(c.case_id)}</span>
                        <span className="min-w-0 flex-1 truncate font-typewriter text-[15px]" title={c.title}>
                          {shortenPaths(c.title)}
                        </span>
                        <SeverityBadge severity={c.severity} />
                        <span className="w-20 shrink-0 whitespace-nowrap text-right font-mono text-[13px] tabular-nums text-muted">
                          {formatShortTime(c.created_at)}
                        </span>
                      </Link>
                    </motion.li>
                  ))}
                </ul>
              ) : (
                placeholder('cases', 3)
              )}
            </Panel>
          </div>

          <Panel
            title="Agents"
            meta={data ? `${data.agents.length} monitored` : undefined}
            footer="Status reflects alerts from the last 24 hours"
            className="xl:min-h-[640px]"
          >
            {data ? (
              <ul className="divide-y divide-hairline/50">
                {data.agents.length === 0 && (
                  <li className="px-5 py-10 text-center text-sm text-muted">No agents seen yet</li>
                )}
                {data.agents.map((a, i) => (
                  <motion.li
                    key={a.agent_id}
                    {...item(after + i)}
                    className="flex items-center gap-3 px-5 py-3"
                  >
                    <AgentMark name={a.name} size={34} />
                    <div className="min-w-0 flex-1 leading-snug">
                      <div className="flex min-w-0 items-center gap-2">
                        <span className="truncate font-mono text-sm font-bold">{a.name}</span>
                        {a.quarantined && <QuarantineStamp />}
                      </div>
                      <div className="truncate font-sans text-xs text-muted" title={a.description}>
                        {[a.description, `last seen ${formatShortTime(a.last_seen_at)}`]
                          .filter(Boolean)
                          .join(' · ')}
                      </div>
                    </div>
                    <SeverityBadge
                      severity={a.severity}
                      label={
                        a.alerts === 0
                          ? 'Normal'
                          : `${a.alerts} ${a.alerts === 1 ? 'alert' : 'alerts'}`
                      }
                    />
                  </motion.li>
                ))}
              </ul>
            ) : (
              placeholder('agents', 3)
            )}
          </Panel>
        </div>
      </div>
    </div>
  )
}
