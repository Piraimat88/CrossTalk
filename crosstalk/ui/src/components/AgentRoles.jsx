import { roleLabel } from '../data/selectors'
import AgentMark from './AgentMark'
import { ArrowRightIcon } from './Icons'

// Agents with their case_agents role, e.g. "agent-a Wrote -> agent-b Read".
// `agents` must be ordered writer -> reader -> other (see selectors.js).
export default function AgentRoles({ agents }) {
  return (
    <span className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-2">
      {agents.map((a, i) => (
        // The arrow stays with the chip it points to, so a wrap never strands it at a line end.
        <span key={a.agent_id} className="inline-flex max-w-full min-w-0 items-center gap-2">
          {i > 0 && agents[i - 1].role === 'writer' && a.role === 'reader' && (
            <ArrowRightIcon width={14} height={14} className="shrink-0 text-stamp-red" />
          )}
          <span
            className="inline-flex min-w-0 max-w-full items-center gap-2 border border-hairline bg-sheet px-2 py-1 text-[13px]"
            title={`${a.name} · ${roleLabel(a.role)}`}
          >
            <AgentMark name={a.name} size={16} />
            <span className="truncate font-mono font-bold">{a.name}</span>
            <span className="shrink-0 text-muted">{roleLabel(a.role)}</span>
          </span>
        </span>
      ))}
    </span>
  )
}
