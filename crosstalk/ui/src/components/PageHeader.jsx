import LiveIndicator from './LiveIndicator'

// connectionLost: a background refresh failed and the page still shows the last data.
export default function PageHeader({ title, subtitle, connectionLost = false }) {
  return (
    <header className="flex shrink-0 items-start justify-between border-b border-gray-200 bg-white px-8 py-6">
      <div>
        <h1 className="text-[26px] font-bold leading-tight">{title}</h1>
        <p className="mt-1 text-sm text-gray-500">{subtitle}</p>
      </div>
      <div className="flex items-center gap-3">
        {connectionLost && (
          <span role="alert" className="text-[13px] font-medium text-amber-700">
            Connection lost, retrying
          </span>
        )}
        <LiveIndicator />
      </div>
    </header>
  )
}
