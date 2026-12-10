import { AnimatePresence, motion } from 'motion/react'
import { useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { getAlerts } from '../api'
import { POLL_MS, useApi } from '../api/useApi'
import AgentRoles from '../components/AgentRoles'
import AgentMark from '../components/AgentMark'
import ErrorState from '../components/ErrorState'
import FileClue from '../components/FileClue'
import FilePath from '../components/FilePath'
import { ArrowRightIcon, SearchIcon } from '../components/Icons'
import MethodBadge from '../components/MethodBadge'
import NewFlash from '../components/NewFlash'
import PageHeader from '../components/PageHeader'
import SegmentedControl from '../components/SegmentedControl'
import SeverityBadge from '../components/SeverityBadge'
import { Skeleton, SkeletonRows, StatCardSkeleton } from '../components/Skeleton'
import StatCard from '../components/StatCard'
import StatusBadge from '../components/StatusBadge'
import {
  alertLabel,
  caseLabel,
  getAgentsInvolved,
  getCriticalCount,
  isAlertOpen,
  methodLabel,
  METHOD_LABELS,
} from '../data/selectors'
import { LAYOUT_TRANSITION, fadeProps, useRowMotion } from '../lib/motion'
import { baseName, shortenPaths } from '../lib/paths'
import { useHoldScroll } from '../lib/useHoldScroll'
import { useNewKeys } from '../lib/useNewKeys'
import { useStickySelection } from '../lib/useStickySelection'
import { formatDetected, formatShortTime, formatTime } from '../utils/formatTime'

const FILTERS = [
  { value: 'all', label: 'All' },
  { value: 'critical', label: 'Critical' },
  { value: 'high', label: 'High' },
  { value: 'medium', label: 'Medium' },
  { value: 'low', label: 'Low' },
]

const METHOD_FILTERS = [
  { value: 'all', label: 'All' },
  ...Object.entries(METHOD_LABELS).map(([value, label]) => ({ value, label })),
]

const NO_ALERTS = []

const COLS =
  'grid grid-cols-[minmax(0,2.2fr)_minmax(0,1.5fr)_minmax(0,1.3fr)_96px_76px] items-center gap-2 px-4'

function Field({ label, children }) {
  return (
    <div className="grid grid-cols-[112px_1fr] items-center gap-2 py-1.5 text-sm">
      <dt className="text-muted">{label}</dt>
      <dd className="min-w-0">{children}</dd>
    </div>
  )
}

function ScoreBar({ score }) {
  const pct = Math.round(score * 100)
  return (
    <span className="flex items-center gap-3">
      <span className="w-10 font-mono font-bold tabular-nums">{pct}%</span>
      <span
        role="meter"
        aria-label="Detection score"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={pct}
        className="h-2.5 flex-1 border border-hairline"
      >
        <span className="block h-full bg-ink" style={{ width: `${pct}%` }} />
      </span>
    </span>
  )
}

// Detail card while the list loads, or when it failed (the list card shows the error).
function AlertDetailPlaceholder({ loading }) {
  return (
    <aside className="flex min-h-[320px] min-w-0 flex-col overflow-hidden border border-hairline bg-sheet">
      {loading ? (
        <div role="status" aria-label="Loading" className="flex-1 px-6 py-5">
          <Skeleton className="h-3 w-24" />
          <Skeleton className="mt-5 h-6 w-3/4" />
          <div className="mt-8 space-y-4">
            {[0, 1, 2, 3, 4].map((i) => (
              <div key={i} className="grid grid-cols-[112px_1fr] gap-2">
                <Skeleton className="h-4 w-16" />
                <Skeleton className="h-4 w-2/3" />
              </div>
            ))}
          </div>
        </div>
      ) : (
        <p className="m-auto px-6 py-12 text-center text-sm text-muted">
          Alert details will appear here.
        </p>
      )}
    </aside>
  )
}

function AlertDetail({ alert }) {
  const navigate = useNavigate()
  return (
    <aside className="flex min-h-0 min-w-0 flex-col overflow-hidden border border-hairline bg-sheet">
      <AnimatePresence mode="wait" initial={false}>
        <motion.div key={alert.detection_id} {...fadeProps} className="flex min-h-0 flex-1 flex-col">
          <div className="border-b border-hairline px-6 py-5">
            <div className="flex items-center justify-between gap-3">
              <span className="font-mono text-xs font-bold tracking-wider text-muted">
                ALERT · {alertLabel(alert.detection_id)}
              </span>
              <span className="pr-1">
                <SeverityBadge severity={alert.severity} stamp />
              </span>
            </div>
            <h2
              className="mt-4 font-typewriter text-xl leading-snug [overflow-wrap:anywhere]"
              title={alert.title}
            >
              {shortenPaths(alert.title)}
            </h2>
          </div>

          <div className="flex-1 overflow-y-auto px-6 py-4">
            <FileClue methods={[alert.method]} file={alert.file} className="mb-4" />
            <dl>
              <Field label="Method">
                <span className="font-semibold">{methodLabel(alert.method)}</span>
              </Field>
              <Field label="Score">
                <ScoreBar score={alert.score} />
              </Field>
              <Field label="Agents">
                {alert.roles.length > 0 ? (
                  <AgentRoles agents={alert.roles} />
                ) : (
                  <span>{alert.agents.join(', ') || '—'}</span>
                )}
              </Field>
              <Field label="File">
                <FilePath path={alert.file} className="text-[13px]" />
              </Field>
              <Field label="Detected">
                <span className="font-mono">{formatDetected(alert.detected_at)}</span>
              </Field>
              <Field label="Case">
                {alert.case ? (
                  <>
                    <span className="mr-2 font-mono font-bold">{caseLabel(alert.case_id)}</span>
                    <StatusBadge status={alert.case.status} />
                  </>
                ) : (
                  <span className="text-muted">—</span>
                )}
              </Field>
            </dl>

            <div className="mt-5 border-l-4 border-hairline bg-paper/60 p-4">
              <h3 className="text-[11px] font-bold tracking-wider text-muted">
                WHY IT WAS FLAGGED
              </h3>
              <p className="mt-2 font-sans text-sm leading-relaxed [overflow-wrap:anywhere]">{alert.summary}</p>
            </div>
          </div>

          {/* A detection that is not in a case has no case to open. */}
          {alert.case_id != null && (
            <div className="flex justify-end border-t border-hairline px-6 py-4">
              <button
                type="button"
                onClick={() => navigate(`/cases?id=${alert.case_id}`)}
                className="group flex items-center gap-2 border-[1.5px] border-ink px-4 py-2 text-[13px] uppercase tracking-wider transition-[background-color,color,transform] duration-150 ease-out hover:bg-ink hover:text-sheet motion-safe:active:scale-[0.98]"
              >
                View related case
                <ArrowRightIcon className="transition-transform duration-150 ease-out motion-safe:group-hover:translate-x-1" />
              </button>
            </div>
          )}
        </motion.div>
      </AnimatePresence>
    </aside>
  )
}

export default function LiveAlerts() {
  const [params, setParams] = useSearchParams()
  const [query, setQuery] = useState('')
  const [severity, setSeverity] = useState('all')
  const [method, setMethod] = useState('all')
  const row = useRowMotion()

  const { data, loading, error, retry } = useApi(getAlerts, [], { poll: POLL_MS })
  const all = data ?? NO_ALERTS
  const openCount = all.filter(isAlertOpen).length
  const requestedId = Number(params.get('id'))
  const selected = useStickySelection(all, requestedId, 'detection_id')
  const newAlerts = useNewKeys(data && data.map((a) => a.detection_id))
  const listRef = useHoldScroll(newAlerts)

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase()
    return all.filter(
      (a) =>
        (severity === 'all' || a.severity === severity) &&
        (method === 'all' || a.method === method) &&
        (!q ||
          a.title.toLowerCase().includes(q) ||
          a.agents.some((n) => n.toLowerCase().includes(q)) ||
          a.file.toLowerCase().includes(q)),
    )
  }, [all, query, severity, method])

  const select = (id) => setParams({ id }, { replace: true })

  // Header line. This page loads alerts, so the time is that of the newest alert.
  let facts = ''
  if (data) {
    const count = getAgentsInvolved(all)
    facts = all.length
      ? `${count} ${count === 1 ? 'agent' : 'agents'} · last alert ${formatTime(all[0].detected_at)}`
      : 'No alerts yet'
  }

  return (
    <div className="flex min-h-full flex-col xl:h-full">
      <PageHeader
        title="Live Alerts"
        subtitle={facts}
        connectionLost={Boolean(data && error)}
      />

      <div className="grid min-h-0 flex-1 grid-cols-1 gap-5 px-8 py-6 xl:grid-cols-[minmax(0,62fr)_minmax(0,38fr)]">
        <div className="flex min-h-0 min-w-0 flex-col gap-5">
          <div aria-label="Case summary" className="flex shrink-0 divide-x divide-hairline border-y-2 border-ink bg-sheet">
            {data ? (
              <>
                <StatCard index={0} label="Open alerts" value={openCount} />
                <StatCard
                  index={1}
                  label="Critical"
                  value={getCriticalCount(all)}
                  valueTone="critical"
                />
                <StatCard index={2} label="Agents involved" value={getAgentsInvolved(all)} />
              </>
            ) : (
              [0, 1, 2].map((i) => (
                <StatCardSkeleton key={i} still={!loading && Boolean(error)} />
              ))
            )}
          </div>

          <section className="flex min-h-0 flex-1 flex-col overflow-hidden border border-hairline bg-sheet">
            <div className="flex shrink-0 flex-wrap items-center gap-3 p-4">
              <label className="relative min-w-72 flex-1">
                <span className="sr-only">Search alerts</span>
                <SearchIcon
                  width={16}
                  height={16}
                  className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted"
                />
                <input
                  type="search"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search event, agent or file"
                  className="h-10 w-full rounded border border-hairline bg-transparent pl-9 placeholder:text-muted pr-3 text-sm outline-none transition-colors duration-150 focus:border-ink focus-visible:outline-none"
                />
              </label>
              <SegmentedControl
                label="Filter by severity"
                options={FILTERS}
                value={severity}
                onChange={setSeverity}
              />
              <SegmentedControl
                label="Filter by method"
                options={METHOD_FILTERS}
                value={method}
                onChange={setMethod}
              />
            </div>

            {/* The table scrolls sideways inside the card instead of widening the page. */}
            <div className="flex min-h-0 flex-1 flex-col overflow-x-auto">
              <div className="flex min-h-0 min-w-[600px] flex-1 flex-col">
                <div
                  className={`${COLS} shrink-0 border-y border-hairline bg-paper py-2 text-xs font-bold uppercase tracking-wider text-muted`}
                >
                  <span>Event</span>
                  <span>Agent</span>
                  <span>File</span>
                  <span className="pr-2 text-right">Time</span>
                  <span>Severity</span>
                </div>

                <div
                  ref={listRef}
                  className="max-h-[440px] min-h-0 flex-1 overflow-y-auto [overflow-anchor:none] xl:max-h-none"
                >
                  {!data && loading && (
                    <SkeletonRows count={6} className="px-5 py-3.5">
                      <Skeleton className="h-4 w-2/3" />
                      <Skeleton className="mt-2 h-3 w-1/3" />
                    </SkeletonRows>
                  )}
                  {!data && !loading && error && <ErrorState what="alerts" onRetry={retry} />}
              <ul className="relative">
                <AnimatePresence mode="popLayout">
                  {visible.map((a, i) => {
                    const active = a.detection_id === selected.detection_id
                    return (
                      <motion.li
                        key={a.detection_id}
                        data-key={a.detection_id}
                        {...row(i)}
                        className="relative isolate border-b border-hairline/60"
                      >
                        {newAlerts.has(a.detection_id) && <NewFlash />}
                        <button
                          type="button"
                          onClick={() => select(a.detection_id)}
                          aria-current={active ? 'true' : undefined}
                          className={`${COLS} w-full py-3 text-left text-sm transition-colors duration-150 focus-visible:-outline-offset-2 ${
                            active ? '' : 'hover:bg-paper/60'
                          }`}
                        >
                          {active && (
                            <motion.span
                              layoutId="alerts-selected-row"
                              transition={LAYOUT_TRANSITION}
                              className="absolute inset-0 -z-10 bg-brand/45 shadow-[inset_4px_0_0_var(--color-brand)]"
                            />
                          )}
                          <span className="min-w-0">
                            <span className="block truncate font-sans font-medium" title={a.title}>
                              {shortenPaths(a.title)}
                            </span>
                            <span className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted">
                              <span className="shrink-0 whitespace-nowrap font-mono">
                                {alertLabel(a.detection_id)}
                              </span>
                              <MethodBadge method={a.method} />
                            </span>
                          </span>
                          <span
                            className="flex min-w-0 items-center gap-2"
                            title={a.agents.join(', ')}
                          >
                            <AgentMark name={a.agents[0]} />
                            <span className="truncate font-mono text-[13px]">{a.agents.join(', ') || '—'}</span>
                          </span>
                          <span className="truncate font-mono text-xs" title={a.file}>
                            {baseName(a.file)}
                          </span>
                          <span className="whitespace-nowrap pr-2 text-right font-mono text-[13px] tabular-nums">
                            {formatTime(a.detected_at)}
                          </span>
                          <span>
                            <SeverityBadge severity={a.severity} />
                          </span>
                        </button>
                      </motion.li>
                    )
                  })}
                </AnimatePresence>
              </ul>

              {data && all.length === 0 && (
                <motion.div {...fadeProps} className="px-5 py-16 text-center">
                  <p className="font-semibold">No alerts yet</p>
                  <p className="mt-1 font-sans text-sm text-muted">
                    Suspicious agent activity will show up here.
                  </p>
                </motion.div>
              )}

              {data && all.length > 0 && visible.length === 0 && (
                <motion.div {...fadeProps} className="px-5 py-16 text-center">
                  <p className="font-semibold">No alerts match your search</p>
                  <p className="mt-1 font-sans text-sm text-muted">
                    Try a different keyword, severity or method.
                  </p>
                </motion.div>
              )}
                </div>
              </div>
            </div>

            <footer className="flex shrink-0 items-center justify-between border-t border-hairline px-5 py-3 text-xs text-muted">
              {data && all.length > 0 ? (
                <>
                  <span>
                    Showing {visible.length} of {all.length} alerts
                  </span>
                  <span>Updated {formatShortTime(all[0].detected_at)}</span>
                </>
              ) : (
                <span>&nbsp;</span>
              )}
            </footer>
          </section>
        </div>

        {selected ? <AlertDetail alert={selected} /> : <AlertDetailPlaceholder loading={loading} />}
      </div>
    </div>
  )
}
