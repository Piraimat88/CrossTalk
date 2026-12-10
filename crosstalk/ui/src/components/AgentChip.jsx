import AgentMark from './AgentMark'

export default function AgentChip({ name }) {
  return (
    <span
      className="inline-flex max-w-full items-center gap-2 border border-hairline bg-sheet px-2 py-1 font-mono text-[13px] font-bold"
      title={name}
    >
      <AgentMark name={name} size={16} />
      <span className="truncate">{name}</span>
    </span>
  )
}
