const styles = {
  critical: { wrap: 'bg-red-50 text-red-700', dot: 'bg-red-500' },
  high: { wrap: 'bg-orange-50 text-orange-600', dot: 'bg-orange-500' },
  medium: { wrap: 'bg-yellow-50 text-yellow-700', dot: 'bg-yellow-500' },
  low: { wrap: 'bg-gray-100 text-gray-600', dot: 'bg-gray-400' },
  none: { wrap: 'bg-gray-100 text-gray-500', dot: 'bg-gray-300' },
  normal: { wrap: 'bg-green-50 text-green-700', dot: 'bg-green-500' },
}
const labels = { none: '—', critical: 'Critical', high: 'High', medium: 'Medium', low: 'Low', normal: 'Normal' }

export default function SeverityBadge({ severity, label }) {
  // No severity (a detection that is not in a case yet) shows a neutral "—".
  const s = styles[severity ?? 'none'] ?? styles.normal
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-semibold ${s.wrap}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${s.dot}`} />
      {label ?? labels[severity ?? 'none']}
    </span>
  )
}
