import { motion } from 'motion/react'
import { NavLink } from 'react-router-dom'
import { BellIcon, FileIcon, FolderIcon, GridIcon } from '../components/Icons'
import LiveIndicator from '../components/LiveIndicator'
import Logo from '../components/Logo'
import { getNavCounts } from '../api'
import { POLL_MS, useApi } from '../api/useApi'
import { LAYOUT_TRANSITION } from '../lib/motion'

const items = [
  { to: '/', label: 'System Overview', icon: GridIcon, end: true },
  { to: '/alerts', label: 'Live Alerts', icon: BellIcon, countKey: 'alerts', badge: true },
  { to: '/cases', label: 'Cases', icon: FolderIcon, countKey: 'cases' },
  { to: '/evidence', label: 'Evidence', icon: FileIcon },
]

// Dark ink, like a filing cabinet: one drawer front per page.
export default function Sidebar() {
  // Counts appear once loaded; if the call fails they stay hidden.
  const { data: navCounts } = useApi(getNavCounts, [], { poll: POLL_MS })

  return (
    <aside className="cabinet flex w-[232px] shrink-0 flex-col overflow-y-auto bg-ink text-paper">
      <div className="flex items-center gap-2.5 px-4 py-5">
        <Logo />
        <span className="font-typewriter text-xl text-sheet">CrossTalk</span>
      </div>

      <nav className="flex flex-col border-t border-sheet/15">
        {items.map(({ to, label, icon: Icon, end, countKey, badge }) => {
          const count = countKey ? navCounts?.[countKey] : null
          return (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              `relative isolate flex items-center gap-3 border-b border-sheet/15 px-5 py-3 text-[13px] uppercase tracking-[0.08em] transition-colors duration-150 focus-visible:-outline-offset-4 ${
                isActive ? 'text-sheet' : 'hover:bg-sheet/5'
              }`
            }
          >
            {({ isActive }) => (
              <>
                {isActive && (
                  <motion.span
                    layoutId="nav-active"
                    transition={LAYOUT_TRANSITION}
                    className="absolute inset-0 -z-10 bg-sheet/10 shadow-[inset_4px_0_0_var(--color-brand)]"
                  />
                )}
                <Icon className={isActive ? 'text-brand' : 'text-hairline'} />
                <span className="flex-1">{label}</span>
                {count != null && (
                  <span
                    className={`tracking-normal ${badge ? 'font-bold text-brand' : 'text-hairline'}`}
                  >
                    {count}
                  </span>
                )}
              </>
            )}
          </NavLink>
          )
        })}
      </nav>

      <div className="mt-auto border-t border-sheet/15 px-5 py-4">
        <div className="mb-1.5 text-[11px] tracking-[0.08em] text-hairline">
          SYSTEM STATUS
        </div>
        <LiveIndicator />
      </div>
    </aside>
  )
}
