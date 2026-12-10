// Placeholder blocks shown while data loads (same radius and spacing as the real UI).
export function Skeleton({ className = '' }) {
  return <span aria-hidden="true" className={`block animate-pulse rounded bg-hairline/30 ${className}`} />
}

// `still` stops the pulse (used when loading failed, so it doesn't look like it is still loading).
export function StatCardSkeleton({ still = false }) {
  return (
    <div role="status" aria-label="Loading" className="flex-1 px-4 py-3">
      <Skeleton className={`h-7 w-3/4 ${still ? 'animate-none' : ''}`} />
    </div>
  )
}

// A list of placeholder rows. `children` renders the inside of one row.
export function SkeletonRows({ count = 5, className = 'px-5 py-3.5', children }) {
  return (
    <ul role="status" aria-label="Loading" className="divide-y divide-hairline/50">
      {Array.from({ length: count }, (_, i) => (
        <li key={i} className={className}>
          {children}
        </li>
      ))}
    </ul>
  )
}
