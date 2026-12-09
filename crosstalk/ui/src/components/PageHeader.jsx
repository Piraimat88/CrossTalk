// subtitle: one line of facts about what the page is showing.
// connectionLost: a background refresh failed and the page still shows the last data.
export default function PageHeader({ title, subtitle, connectionLost = false }) {
  return (
    <header className="flex shrink-0 items-start justify-between gap-4 border-b border-hairline px-8 py-5">
      <div className="min-w-0">
        <h1 className="font-typewriter text-[28px] leading-tight">{title}</h1>
        {/* The line keeps its height while the data loads. */}
        <p className="mt-1 text-sm text-muted">{subtitle || '\u00a0'}</p>
      </div>
      {connectionLost && (
        <span role="alert" className="shrink-0 text-[13px] font-bold text-stamp-orange">
          Connection lost, retrying
        </span>
      )}
    </header>
  )
}
