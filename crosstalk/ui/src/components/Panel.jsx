import { Link } from 'react-router-dom'
import { ArrowRightIcon } from './Icons'

export default function Panel({ title, to, meta, footer, className = '', children }) {
  return (
    <section className={`flex flex-col overflow-hidden border border-hairline bg-sheet ${className}`}>
      <header className="flex items-center justify-between px-5 py-3.5">
        <h2 className="text-[13px] font-bold uppercase tracking-wider text-ink">{title}</h2>
        {to && (
          <Link to={to} className="group flex items-center gap-1.5 text-xs font-semibold text-ink">
            View all
            <ArrowRightIcon className="transition-transform duration-150 ease-out motion-safe:group-hover:translate-x-0.5" />
          </Link>
        )}
        {meta && <span className="font-mono text-xs text-muted">{meta}</span>}
      </header>
      <div className="flex-1 border-t border-hairline">{children}</div>
      {footer && (
        <footer className="border-t border-hairline px-5 py-3 font-sans text-xs text-muted">{footer}</footer>
      )}
    </section>
  )
}
