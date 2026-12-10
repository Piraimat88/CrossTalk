import { motion } from 'motion/react'
import { useItemMotion } from '../lib/motion'
import CountUp from './CountUp'

// One entry of the case summary strip. The page draws the strip and the dividers.
export default function StatCard({ label, value, note, noteTone, valueTone, index = 0 }) {
  const item = useItemMotion()
  return (
    <motion.div {...item(index)} className="flex min-w-0 flex-1 items-baseline gap-3 px-4 py-3">
      <span
        className={`font-mono text-2xl font-bold leading-none tabular-nums ${valueTone === 'critical' ? 'text-stamp-red' : 'text-ink'}`}
      >
        <CountUp value={value} id={label} />
      </span>
      <span className="min-w-0 font-mono leading-tight">
        <span className="block text-[13px] font-bold uppercase tracking-wide">{label}</span>
        {note && (
          <span
            className={`block text-xs ${noteTone === 'critical' ? 'font-bold text-stamp-red' : 'text-muted'}`}
          >
            {note}
          </span>
        )}
      </span>
    </motion.div>
  )
}
