const styles = {
  critical: 'text-stamp-red',
  high: 'text-stamp-orange',
  medium: 'text-muted',
  low: 'text-muted',
  none: 'text-muted',
  normal: 'text-muted',
}
const labels = { none: '—', critical: 'Critical', high: 'High', medium: 'Medium', low: 'Low', normal: 'Normal' }

// A rubber stamp. `stamp` is the large, tilted one for detail headers; lists and tables use
// the small straight one.
export default function SeverityBadge({ severity, label, stamp = false }) {
  // No severity (a detection that is not in a case yet) shows a neutral "—".
  const color = styles[severity ?? 'none'] ?? styles.normal
  return (
    <span className={`stamp ${color} ${stamp ? 'stamp-large -rotate-6' : ''}`}>
      {label ?? labels[severity ?? 'none']}
    </span>
  )
}
