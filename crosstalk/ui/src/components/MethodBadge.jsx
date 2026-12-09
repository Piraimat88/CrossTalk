import { methodLabel } from '../data/selectors'

export default function MethodBadge({ method }) {
  return (
    <span className="inline-flex shrink-0 items-center whitespace-nowrap border border-hairline px-1.5 py-px text-[11px] text-muted">
      {methodLabel(method)}
    </span>
  )
}
