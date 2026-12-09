const styles = {
  open: 'text-ink',
  in_review: 'text-muted border-dashed!',
  confirmed: 'text-stamp-red',
  dismissed: 'text-muted line-through',
}
const labels = { open: 'Open', in_review: 'In review', confirmed: 'Confirmed', dismissed: 'Dismissed' }

// `stamp` is the large, tilted one for detail headers.
export default function StatusBadge({ status, stamp = false }) {
  return (
    <span className={`stamp ${styles[status] ?? styles.open} ${stamp ? 'stamp-large -rotate-4' : ''}`}>
      {labels[status] ?? status}
    </span>
  )
}
