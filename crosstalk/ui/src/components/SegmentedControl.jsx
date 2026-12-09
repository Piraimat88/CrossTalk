import { motion } from 'motion/react'
import { useId } from 'react'
import { LAYOUT_TRANSITION } from '../lib/motion'

const VARIANTS = {
  // Ruled tray with a sliding marker stroke (Live Alerts severity and method filters).
  tray: {
    wrap: 'flex flex-wrap border border-hairline p-0.5',
    button: 'px-2.5 py-1.5',
    pill: 'bg-brand',
    on: 'text-ink',
    off: 'text-muted hover:text-ink',
    countOn: '',
    countOff: '',
  },
  // Ruled tray with an ink sliding block (Cases status filter).
  outline: {
    wrap: 'inline-flex border border-hairline p-0.5',
    button: 'px-3 py-1.5',
    pill: 'bg-ink',
    on: 'text-sheet',
    off: 'text-muted hover:text-ink',
    countOn: 'text-hairline',
    countOff: 'text-muted',
  },
}

export default function SegmentedControl({ options, value, onChange, label, variant = 'tray' }) {
  const id = useId()
  const v = VARIANTS[variant]
  return (
    <div role="group" aria-label={label} className={v.wrap}>
      {options.map((o) => {
        const active = o.value === value
        return (
          <button
            key={o.value}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(o.value)}
            className={`relative isolate text-[13px] transition-colors duration-150 motion-safe:active:scale-[0.98] ${v.button} ${active ? v.on : v.off}`}
          >
            {active && (
              <motion.span
                layoutId={id}
                transition={LAYOUT_TRANSITION}
                className={`absolute inset-0 -z-10 ${v.pill}`}
              />
            )}
            <span className="flex items-center gap-1.5">
              {o.label}
              {o.count != null && (
                <span className={active ? v.countOn : v.countOff}>{o.count}</span>
              )}
            </span>
          </button>
        )
      })}
    </div>
  )
}
