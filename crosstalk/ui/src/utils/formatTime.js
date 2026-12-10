// All dates and times shown in the UI are formatted here: 12-hour clock, in the viewer's
// local time zone. The API sends UTC times like '2026-12-03T12:38:18.620Z'.
const format = (options) => {
  const formatter = new Intl.DateTimeFormat('en-US', options)
  return (iso) => {
    const date = new Date(iso ?? NaN)
    if (Number.isNaN(date.getTime())) return '—'
    // Intl puts a narrow space before AM/PM that the mono fonts may not have. A normal
    // non-breaking space looks right and keeps the time on one line.
    return formatter.format(date).replace(/\s/g, (s) => (s === ' ' ? s : ' '))
  }
}

const date = format({ month: 'short', day: 'numeric', year: 'numeric' })

// -> '7:55:43 PM'
export const formatTime = format({ hour: 'numeric', minute: '2-digit', second: '2-digit', hour12: true })

// -> '7:55 PM'
export const formatShortTime = format({ hour: 'numeric', minute: '2-digit', hour12: true })

// -> 'Dec 9, 2026 · 7:55:43 PM'
export const formatDetected = (iso) => `${date(iso)} · ${formatTime(iso)}`

// -> 'Dec 9, 2026 · 7:55 PM'
export const formatOpened = (iso) => `${date(iso)} · ${formatShortTime(iso)}`
