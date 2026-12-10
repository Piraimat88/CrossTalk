import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { getCaseEvidence, getEvidenceContent, getEvidenceList } from '../api'
import { useApi } from '../api/useApi'
import AgentChip from '../components/AgentChip'
import ErrorState from '../components/ErrorState'
import FilePath from '../components/FilePath'
import { CheckIcon, CopyIcon, DownloadIcon } from '../components/Icons'
import PageHeader from '../components/PageHeader'
import { Skeleton, SkeletonRows } from '../components/Skeleton'
import {
  caseLabel,
  evidenceTag,
  formatSize,
  shortHash,
} from '../data/selectors'
import { DURATION, EASE, LAYOUT_TRANSITION, fadeProps, useRowMotion } from '../lib/motion'
import { formatDetected, formatTime } from '../utils/formatTime'

const NO_FILES = []

// The API's own words when it cannot give a file (missing on disk, outside the evidence
// folder). Other failures, such as the server being down, get the default message.
const fileProblem = (error) => ([403, 404].includes(error.status) ? error.detail : undefined)

// `content` is the state of the content request: { data, error, retry }.
function FileBody({ file, content }) {
  const [copied, setCopied] = useState(false)
  const timer = useRef(null)
  // Just after another file is picked, `data` still belongs to the previous one.
  const loaded = content.data?.evidenceId === file.evidence_id ? content.data : null
  const text = loaded?.text
  const lines = text == null ? [] : text.split('\n')

  useEffect(() => () => clearTimeout(timer.current), [])

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text)
    } catch {
      return
    }
    setCopied(true)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => setCopied(false), 1500)
  }

  const download = () => {
    const url = URL.createObjectURL(new Blob([text], { type: 'text/plain' }))
    const a = document.createElement('a')
    a.href = url
    a.download = file.name
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <>
      <div className="flex shrink-0 items-start justify-between gap-4 px-7 py-5">
        <div className="min-w-0">
          <h2 className="truncate font-mono text-xl font-bold" title={file.name}>
            {file.name}
          </h2>
          <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[13px]">
            <AgentChip name={file.agent || 'Unknown agent'} />
            <Link to={`/cases?id=${file.case_id}`} className="font-mono font-bold underline">
              {caseLabel(file.case_id)}
            </Link>
            <span className="font-mono text-muted">{formatDetected(file.captured_at)}</span>
          </div>
        </div>
        <div className="flex shrink-0 gap-2">
          <button
            type="button"
            onClick={copy}
            disabled={text == null}
            className="flex items-center gap-2 rounded border border-hairline px-3.5 py-2 text-[13px] font-semibold transition-[background-color,transform] duration-150 ease-out hover:bg-paper motion-safe:active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-40"
          >
            <span className="relative flex h-[15px] w-[15px] items-center justify-center">
              <AnimatePresence mode="wait" initial={false}>
                <motion.span
                  key={copied ? 'check' : 'copy'}
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: DURATION.fast / 1.5, ease: EASE }}
                  className="flex"
                >
                  {copied ? <CheckIcon className="text-stamp-green" /> : <CopyIcon />}
                </motion.span>
              </AnimatePresence>
            </span>
            {copied ? 'Copied' : 'Copy'}
          </button>
          <button
            type="button"
            onClick={download}
            disabled={text == null}
            className="flex items-center gap-2 rounded bg-ink px-3.5 py-2 text-[13px] font-semibold text-sheet transition-[background-color,transform] duration-150 ease-out hover:bg-black motion-safe:active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-ink"
          >
            <DownloadIcon className="text-brand" /> Download
          </button>
        </div>
      </div>

      <div className="flex shrink-0 items-center gap-3 border-y border-hairline bg-paper px-7 py-2.5 text-xs">
        <span className="text-muted">Path</span>
        <FilePath path={file.path} className="flex-1" />
        <span className="shrink-0 text-muted">SHA-256</span>
        <span className="shrink-0 font-mono" title={file.sha256}>
          {shortHash(file.sha256)}
        </span>
      </div>

      <div className="max-h-[480px] min-h-0 flex-1 overflow-auto bg-[#FCF9F0] py-4 font-mono text-[13px] leading-6 xl:max-h-none">
        {text != null ? (
          <div>
            {lines.map((line, i) => (
              <div key={i} className="flex">
                <span className="w-14 shrink-0 select-none pr-4 text-right text-muted/70">
                  {i + 1}
                </span>
                {/* Long lines wrap; the number stays level with the first row. */}
                <span className="min-w-0 flex-1 whitespace-pre-wrap pr-7 [overflow-wrap:anywhere]">
                  {line || ' '}
                </span>
              </div>
            ))}
          </div>
        ) : content.error ? (
          <ErrorState
            what="file content"
            message={fileProblem(content.error)}
            onRetry={content.retry}
            className="font-sans"
          />
        ) : (
          <div role="status" aria-label="Loading" className="space-y-3 px-7 py-2">
            {['w-2/3', 'w-5/6', 'w-1/2', 'w-3/4', 'w-2/5'].map((w) => (
              <Skeleton key={w} className={`h-4 ${w}`} />
            ))}
          </div>
        )}
      </div>

      <footer className="flex shrink-0 items-center justify-between gap-4 border-t border-hairline px-7 py-3 font-mono text-xs text-muted">
        <span>
          {text != null ? `${lines.length} lines · ` : ''}
          {formatSize(loaded?.size ?? file.size_bytes)}
        </span>
        {loaded?.truncated && (
          <span className="border border-stamp-orange px-2 py-0.5 font-bold text-stamp-orange">
            Preview truncated · Copy and Download include only the part shown
          </span>
        )}
      </footer>
    </>
  )
}

function FilePreview({ file, content }) {
  return (
    <article className="flex min-h-0 min-w-0 flex-col overflow-hidden border border-hairline bg-sheet">
      <AnimatePresence mode="wait" initial={false}>
        <motion.div key={file.evidence_id} {...fadeProps} className="flex min-h-0 flex-1 flex-col">
          <FileBody file={file} content={content} />
        </motion.div>
      </AnimatePresence>
    </article>
  )
}

export default function Evidence() {
  const [params, setParams] = useSearchParams()
  const row = useRowMotion()
  const caseId = params.get('case')

  const { data, loading, error, retry } = useApi(
    caseId ? () => getCaseEvidence(caseId) : getEvidenceList,
    [caseId],
  )
  const visible = data ?? NO_FILES
  const requestedId = Number(params.get('id'))
  const selected = visible.find((f) => f.evidence_id === requestedId) ?? visible[0]
  const selectedId = selected?.evidence_id

  // The file body is a second request, made once a file is selected.
  const content = useApi(selectedId ? () => getEvidenceContent(selectedId) : null, [selectedId])

  const caseCount = new Set(visible.map((f) => f.case_id)).size
  const facts = data
    ? `${visible.length} ${visible.length === 1 ? 'file' : 'files'} · ${caseCount} ${caseCount === 1 ? 'case' : 'cases'}`
    : ''

  const select = (id) => {
    const next = new URLSearchParams(params)
    next.set('id', id)
    setParams(next, { replace: true })
  }

  return (
    <div className="flex min-h-full flex-col xl:h-full">
      <PageHeader title="Evidence" subtitle={facts} />

      <div className="grid min-h-0 flex-1 grid-cols-1 gap-6 px-8 py-6 xl:grid-cols-[minmax(0,35fr)_minmax(0,65fr)]">
        <section className="flex max-h-[480px] min-h-0 min-w-0 flex-col overflow-hidden border border-hairline bg-sheet xl:max-h-none">
          <header className="flex shrink-0 items-center justify-between gap-3 px-5 py-4">
            <h2 className="truncate text-[13px] font-bold uppercase tracking-wider">
              {caseId ? `Files for ${caseLabel(caseId)}` : 'All files'}
            </h2>
            <span className="flex shrink-0 items-center gap-3 text-xs text-muted">
              {data && `${visible.length} ${visible.length === 1 ? 'file' : 'files'}`}
              {caseId && (
                <Link to="/evidence" className="font-semibold text-ink underline">
                  Show all
                </Link>
              )}
            </span>
          </header>

          <div className="min-h-0 flex-1 overflow-y-auto border-t border-hairline">
            {!data && loading && (
              <SkeletonRows count={6} className="flex items-center gap-3 px-5 py-3">
                <Skeleton className="h-10 w-10 shrink-0" />
                <span className="block min-w-0 flex-1">
                  <Skeleton className="h-4 w-2/3" />
                  <Skeleton className="mt-2 h-3 w-1/2" />
                </span>
              </SkeletonRows>
            )}
            {!data && !loading && error && <ErrorState what="evidence" onRetry={retry} />}
            <ul className="relative space-y-2.5 p-3">
              <AnimatePresence mode="popLayout">
                {visible.map((f, i) => {
                  const active = f.evidence_id === selected.evidence_id
                  return (
                    <motion.li key={f.evidence_id} {...row(i)} className="relative">
                      <button
                        type="button"
                        aria-current={active ? 'true' : undefined}
                        onClick={() => select(f.evidence_id)}
                        className="group block w-full text-left focus-visible:-outline-offset-2"
                      >
                        {/* An evidence tag: clipped corners on the left and a punched hole. */}
                        <span className={`block p-px [clip-path:polygon(14px_0,100%_0,100%_100%,14px_100%,0_calc(100%-14px),0_14px)] ${active ? 'bg-ink' : 'bg-hairline'}`}>
                          <span className="relative isolate flex gap-3 bg-sheet py-2.5 pl-3 pr-3.5 [clip-path:polygon(14px_0,100%_0,100%_100%,14px_100%,0_calc(100%-14px),0_14px)]">
                            {active ? (
                              <motion.span
                                layoutId="evidence-selected-row"
                                transition={LAYOUT_TRANSITION}
                                className="absolute inset-0 -z-10 bg-brand/45"
                              />
                            ) : (
                              <span className="absolute inset-0 -z-10 group-hover:bg-paper/60" />
                            )}
                            <span
                              aria-hidden="true"
                              className="h-3 w-3 shrink-0 self-center rounded-full border border-muted bg-paper"
                            />
                            <span className="min-w-0 flex-1">
                              <span className="flex items-center gap-2">
                                <span className="stamp text-muted">{evidenceTag(f.kind)}</span>
                                <span
                                  className="truncate font-mono text-[13px] font-bold"
                                  title={f.name}
                                >
                                  {f.name}
                                </span>
                              </span>
                              <span className="mt-1.5 flex justify-between gap-2 font-mono text-xs text-muted">
                                <span>{caseLabel(f.case_id)}</span>
                                <span className="whitespace-nowrap tabular-nums">{formatTime(f.captured_at)}</span>
                              </span>
                              <span
                                className="block truncate font-mono text-xs text-muted"
                                title={f.sha256}
                              >
                                SHA-256 {shortHash(f.sha256)}
                              </span>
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
                No evidence files for this case.
              </motion.p>
            )}
          </div>
        </section>

        {selected ? (
          <FilePreview file={selected} content={content} />
        ) : (
          <div className="flex min-h-[320px] items-center justify-center border border-hairline bg-sheet text-sm text-muted">
            {loading ? <Skeleton className="h-4 w-40" /> : 'Select a file to preview it.'}
          </div>
        )}
      </div>
    </div>
  )
}
