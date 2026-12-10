// Shown next to an agent that is cut off from the shared store.
export default function QuarantineStamp({ className = '' }) {
  return <span className={`stamp -rotate-4 text-stamp-red ${className}`}>Quarantined</span>
}
