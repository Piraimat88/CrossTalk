import { AnimatePresence, motion } from 'motion/react'
import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { getCases } from '../api'
import { POLL_MS, useApi } from '../api/useApi'
import ErrorState from '../components/ErrorState'
import EvidenceBoard from '../components/EvidenceBoard'
import FileClue from '../components/FileClue'
import { ArrowRightIcon } from '../components/Icons'
import MethodBadge from '../components/MethodBadge'
import NewFlash from '../components/NewFlash'
import PageHeader from '../components/PageHeader'
import ResponseLog from '../components/ResponseLog'
import SegmentedControl from '../components/SegmentedControl'
import SeverityBadge from '../components/SeverityBadge'
import { Skeleton, SkeletonRows } from '../components/Skeleton'
import StatusBadge from '../components/StatusBadge'
import {
  caseLabel,
  isCaseOpen,
} from '../data/selectors'
import { LAYOUT_TRANSITION, fadeProps, useRowMotion } from '../lib/motion'
import { shortenPaths } from '../lib/paths'
import { useHoldScroll } from '../lib/useHoldScroll'
import { useNewKeys } from '../lib/useNewKeys'
import { useStickySelection } from '../lib/useStickySelection'
import { formatOpened, formatShortTime } from '../utils/formatTime'

const NO_CASES = []
const firstOpenCase = (cases) => cases.find(isCaseOpen)

// Detail card while the list loads, or when it failed (the list card shows the error).
function CaseDetailPlaceholder({ loading }) {
  return (
    <article className="flex min-h-[320px] min-w-0 flex-col overflow-hidden border border-hairline bg-sheet">
      {loading ? (
        <div role="status" aria-label="Loading" className="flex-1 px-7 py-5">
          <Skeleton className="h-3 w-40" />
          <Skeleton className="mt-4 h-7 w-3/4" />
          <div className="mt-8 grid grid-cols-3 gap-6">
            {[0, 1, 2].map((i) => (
              <div key={i}>
                <Skeleton className="h-3 w-16" />
                <Skeleton className="mt-3 h-5 w-full" />
              </div>
            ))}
          </div>
          <Skeleton className="mt-6 h-20 w-full" />
          <Skeleton className="mt-6 h-4 w-1/2" />
          <Skeleton className="mt-3 h-4 w-2/3" />
        </div>
      ) : (
        <p className="m-auto px-7 py-12 text-center text-sm text-muted">
          Case details will appear here.
        </p>
      )}
    </article>
  )
}

function CaseDetail({ item }) {
  const navigate = useNavigate()
  const evidenceCount = item.evidence_count
  const timeline = item.timeline.slice(0, 4)

  return (
    <article className="flex min-h-0 min-w-0 flex-col overflow-hidden border border-hairline bg-sheet">
      <AnimatePresence mode="wait" initial={false}>
        <motion.div key={item.case_id} {...fadeProps} className="flex min-h-0 flex-1 flex-col">
          <div className="shrink-0 border-b border-hairline px-7 py-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span className="font-mono text-xs font-bold tracking-wider text-muted">
                CASE · {caseLabel(item.case_id)} · OPENED {formatOpened(item.created_at)}
              </span>
              <span className="flex items-center gap-4 pr-1">
                <SeverityBadge severity={item.severity} stamp />
                <StatusBadge status={item.status} stamp />
              </span>
            </div>
            <h2
              className="mt-3 font-typewriter text-2xl leading-snug [overflow-wrap:anywhere]"
              title={item.title}
            >
              {shortenPaths(item.title)}
            </h2>
          </div>

          <div className="min-h-0 flex-1 overflow-y-auto px-7 py-6">
            <EvidenceBoard agents={item.agents} file={item.file} />
            <FileClue methods={item.methods} file={item.file} className="mt-4" />

            <div className="mt-5 min-w-0 border-l-4 border-hairline bg-paper/60 p-4">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-[11px] font-bold tracking-wider text-muted">
                  DETECTION REASON
                </h3>
                {item.methods.map((m) => (
                  <MethodBadge key={m} method={m} />
                ))}
              </div>
              <p className="mt-2 font-sans text-sm leading-relaxed [overflow-wrap:anywhere]">{item.reason}</p>
            </div>

            <h3 className="mt-7 text-[11px] font-bold tracking-wider text-muted">TIMELINE</h3>
            <ol className="mt-3">
              {timeline.map((e, i) => {
                const last = i === timeline.length - 1
                return (
                  <li key={e.event_id} className="grid grid-cols-[66px_24px_1fr] gap-x-2">
                    <span className="whitespace-nowrap pt-0.5 text-right font-mono text-[13px] tabular-nums text-muted">
                      {formatShortTime(e.time)}
                    </span>
                    <span className="relative flex justify-center">
                      <span
                        className={`z-10 mt-1.5 h-2.5 w-2.5 rounded-full border ${
                          last ? 'border-stamp-red bg-stamp-red' : 'border-muted bg-sheet'
                        }`}
                      />
                      {!last && <span className="absolute bottom-0 top-4 w-px bg-hairline" />}
                    </span>
                    <span className="min-w-0 pb-4">
                      <span className="block font-sans text-sm font-semibold [overflow-wrap:anywhere]">{e.title}</span>
                      <span className="block font-mono text-[13px] text-muted">{e.agent}</span>
                    </span>
                  </li>
                )
              })}
            </ol>

            <h3 className="mt-3 text-[11px] font-bold tracking-wider text-muted">RESPONSE</h3>
            <ResponseLog entries={item.response ?? []} />
          </div>

          <footer className="flex shrink-0 items-center justify-between gap-4 border-t border-hairline px-7 py-4">
            <span className="text-[13px] text-muted">
              {evidenceCount === 0
                ? 'No evidence files attached'
                : `${evidenceCount} evidence ${evidenceCount === 1 ? 'file' : 'files'} attached`}
            </span>
            <button
              type="button"
              disabled={evidenceCount === 0}
              onClick={() => navigate(`/evidence?case=${item.case_id}`)}
              className="group flex items-center gap-2 border-[1.5px] border-ink px-4 py-2 text-[13px] uppercase tracking-wider transition-[background-color,color,transform] duration-150 ease-out enabled:hover:bg-ink enabled:hover:text-sheet motion-safe:enabled:active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-40"
            >
              View evidence
              <ArrowRightIcon className="transition-transform duration-150 ease-out motion-safe:group-enabled:group-hover:translate-x-1" />
            </button>
          </footer>
        </motion.div>
      </AnimatePresence>
    </article>
  )
}

const FILTERS = [
  { value: 'all', label: 'All' },
  { value: 'open', label: 'Open' },
  { value: 'closed', label: 'Closed' },
]

export default function Cases() {
  const [params, setParams] = useSearchParams()
  const [filter, setFilter] = useState('all')
  const row = useRowMotion()

  const { data, loading, error, retry } = useApi(getCases, [], { poll: POLL_MS })
  const all = data ?? NO_CASES
  const matches = (c, f) => f === 'all' || (f === 'open' ? isCaseOpen(c) : !isCaseOpen(c))
  const options = FILTERS.map((f) => ({
    ...f,
    count: data ? all.filter((c) => matches(c, f.value)).length : undefined,
  }))
  const visible = all.filter((c) => matches(c, filter))
  const openCount = all.filter(isCaseOpen).length
  const facts = data ? `${openCount} open · ${all.length - openCount} closed` : ''
  const requestedId = Number(params.get('id'))
  const selected = useStickySelection(all, requestedId, 'case_id', firstOpenCase)
  const newCases = useNewKeys(data && data.map((c) => c.case_id))
  const listRef = useHoldScroll(newCases)

  return (
    <div className="flex min-h-full flex-col xl:h-full">
      <PageHeader
        title="Cases"
        subtitle={facts}
        connectionLost={Boolean(data && error)}
      />

      <div className="grid min-h-0 flex-1 grid-cols-1 gap-6 px-8 py-6 xl:grid-cols-[minmax(0,35fr)_minmax(0,65fr)]">
        <section className="flex max-h-[480px] min-h-0 min-w-0 flex-col overflow-hidden border border-hairline bg-sheet xl:max-h-none">
          <div className="shrink-0 border-b border-hairline p-4">
            <SegmentedControl
              variant="outline"
              label="Filter cases by status"
              options={options}
              value={filter}
              onChange={setFilter}
            />
          </div>

          <div ref={listRef} className="min-h-0 flex-1 overflow-y-auto [overflow-anchor:none]">
            {!data && loading && (
              <SkeletonRows count={6} className="px-5 py-4">
                <Skeleton className="h-3 w-1/3" />
                <Skeleton className="mt-2.5 h-4 w-3/4" />
                <Skeleton className="mt-3 h-5 w-1/2" />
              </SkeletonRows>
            )}
            {!data && !loading && error && <ErrorState what="cases" onRetry={retry} />}
            <ul className="relative px-3 pb-3">
              <AnimatePresence mode="popLayout">
                {visible.map((c, i) => {
                  const active = c.case_id === selected.case_id
                  return (
                    <motion.li
                      key={c.case_id}
                      data-key={c.case_id}
                      {...row(i)}
                      className="relative pt-3"
                    >
                      <button
                        type="button"
                        aria-current={active ? 'true' : undefined}
                        onClick={() => setParams({ id: c.case_id }, { replace: true })}
                        className="group block w-full text-left focus-visible:-outline-offset-2"
                      >
                        {/* Folder tab, overlapping the folder's top edge by its border. */}
                        <span
                          className={`relative z-10 -mb-px inline-block rounded-t border border-b-0 px-3 pb-0.5 pt-1 font-mono text-xs font-bold tracking-wider transition-colors duration-150 ${
                            active ? 'border-ink bg-brand' : 'border-hairline bg-paper'
                          }`}
                        >
                          CASE {caseLabel(c.case_id)}
                        </span>
                        <span
                          className={`relative isolate block border px-3.5 py-3 transition-colors duration-150 ${
                            active ? 'border-ink' : 'border-hairline bg-paper/35 group-hover:bg-paper/70'
                          }`}
                        >
                          {newCases.has(c.case_id) && <NewFlash />}
                          {active && (
                            <motion.span
                              layoutId="cases-selected-row"
                              transition={LAYOUT_TRANSITION}
                              className="absolute inset-0 -z-10 bg-brand/45"
                            />
                          )}
                          <span className="block truncate font-typewriter text-[15px]" title={c.title}>
                            {shortenPaths(c.title)}
                          </span>
                          <span className="mt-2.5 flex items-center gap-2">
                            <SeverityBadge severity={c.severity} />
                            <StatusBadge status={c.status} />
                            <span className="ml-auto whitespace-nowrap font-mono text-xs tabular-nums text-muted">
                              {formatShortTime(c.created_at)}
                            </span>
                          </span>
                        </span>
                      </button>
                    </motion.li>
                  )
                })}
              </AnimatePresence>
            </ul>
            {data && visible.length === 0 && (
              <motion.p {...fadeProps} className="px-5 py-12 text-center text-sm text-muted">
                No cases in this view.
              </motion.p>
            )}
          </div>
        </section>

        {selected ? <CaseDetail item={selected} /> : <CaseDetailPlaceholder loading={loading} />}
      </div>
    </div>
  )
}
