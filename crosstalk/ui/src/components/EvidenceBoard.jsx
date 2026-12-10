import { roleLabel } from '../data/selectors'
import { baseName, dirName } from '../lib/paths'
import AgentMark from './AgentMark'
import FilePath from './FilePath'
import { FileIcon } from './Icons'
import QuarantineStamp from './QuarantineStamp'

// The columns have no grid gap (each pads itself), so a column's middle, where its pin is,
// sits at a known percentage of the width. `pins` are those percentages, left to right.
const LAYOUTS = {
  both: { columns: '@lg:grid-cols-[1fr_1.3fr_1fr]', pins: [15.15, 50, 84.85] },
  leftOnly: { columns: '@lg:grid-cols-[1fr_1.6fr]', pins: [19.23, 69.23] },
  rightOnly: { columns: '@lg:grid-cols-[1.6fr_1fr]', pins: [30.77, 80.77] },
}

// A red string hanging from pin to pin, across the blank strip at the top of the cards.
function RedString({ pins }) {
  const path = pins
    .slice(1)
    .map((x, i) => `Q ${(pins[i] + x) / 2} 39 ${x} 1`)
    .join(' ')
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 100 40"
      preserveAspectRatio="none"
      className="pointer-events-none absolute inset-x-4 top-5 z-10 hidden h-10 w-[calc(100%-2rem)] text-stamp-red @lg:block"
      fill="none"
      stroke="currentColor"
    >
      <path d={`M ${pins[0]} 1 ${path}`} strokeWidth="2" vectorEffect="non-scaling-stroke" />
    </svg>
  )
}

// A short upright string between two cards that are stacked.
const Link = ({ className = '' }) => (
  <span aria-hidden="true" className={`mx-auto block h-5 w-0.5 bg-stamp-red ${className}`} />
)

function Card({ children, className = '', title }) {
  return (
    <div className={`relative min-w-0 border bg-sheet px-3 pb-3 pt-7 ${className}`} title={title}>
      <span
        aria-hidden="true"
        className="absolute -top-1 left-1/2 z-20 h-2.5 w-2.5 -translate-x-1/2 rounded-full border border-ink/40 bg-stamp-red"
      />
      {children}
    </div>
  )
}

function AgentCards({ agents }) {
  return (
    <div className="min-w-0 @lg:px-3">
      {agents.map((a, i) => (
        <div key={a.agent_id}>
          {i > 0 && <Link />}
          <Card className="border-hairline" title={`${a.name} · ${roleLabel(a.role)}`}>
            <div className="flex min-w-0 items-center gap-2.5">
              <AgentMark name={a.name} size={24} />
              <span className="min-w-0 leading-tight">
                <span className="block truncate text-[13px] font-bold">{a.name}</span>
                <span className="block text-xs text-muted">{roleLabel(a.role)}</span>
              </span>
            </div>
            {a.quarantined && <QuarantineStamp className="mt-2" />}
          </Card>
        </div>
      ))}
    </div>
  )
}

// writer -> file -> reader. Agents with another role stand with the writers. With one side
// empty (a single agent, or none identified) the board has two cards.
export default function EvidenceBoard({ agents, file }) {
  const left = agents.filter((a) => a.role !== 'reader')
  const right = agents.filter((a) => a.role === 'reader')
  const unknown = agents.length === 0
  const hasLeft = left.length > 0 || unknown

  let layout = LAYOUTS.rightOnly
  if (hasLeft) layout = right.length > 0 ? LAYOUTS.both : LAYOUTS.leftOnly

  return (
    <div className="@container">
      <div className="relative border border-hairline bg-paper px-4 py-5">
        <RedString pins={layout.pins} />
        <div className={`grid grid-cols-1 items-start ${layout.columns}`}>
          {unknown && (
            <div className="min-w-0 @lg:px-3">
              <Card className="border-dashed border-muted">
                <div className="flex items-center gap-2.5">
                  <AgentMark size={24} />
                  <span className="text-[13px] text-muted">Unknown agent</span>
                </div>
              </Card>
            </div>
          )}
          {left.length > 0 && <AgentCards agents={left} />}
          {hasLeft && <Link className="@lg:hidden" />}

          <div className="min-w-0 @lg:px-3">
            <Card className="border-ink">
              {file ? (
                <>
                  <div className="flex min-w-0 items-start gap-2">
                    <FileIcon className="shrink-0 text-muted" />
                    <span className="min-w-0 text-[13px] font-bold [overflow-wrap:anywhere]">
                      {baseName(file)}
                    </span>
                  </div>
                  {dirName(file) && <FilePath path={file} className="mt-1.5 text-xs text-muted" />}
                </>
              ) : (
                <span className="text-[13px] text-muted">No file recorded</span>
              )}
            </Card>
          </div>

          {right.length > 0 && <Link className="@lg:hidden" />}
          {right.length > 0 && <AgentCards agents={right} />}
        </div>
      </div>
    </div>
  )
}
