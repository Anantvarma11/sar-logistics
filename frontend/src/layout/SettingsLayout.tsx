import { ChevronDown, Menu } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router'
import { Button } from '@/components/ui'
import { readSaved, save } from '@/lib/storage'
import { SETTINGS_TITLE } from './SettingsFrame'
import { settingsGroups } from './settingsNavigation'

const SAVED = 'settings-groups'

function savedGroups(): string[] {
  const saved = readSaved(SAVED)?.split('|') ?? []
  return settingsGroups.map((group) => group.name).filter((name) => saved.includes(name))
}

/** The second menu: beside the page from 900 px, and behind a button on smaller screens. */
export function SettingsLayout() {
  const { pathname } = useLocation()
  const current = settingsGroups.find(({ links }) => links.some(({ to }) => pathname === `/settings/${to}`))?.name
  const [open, setOpen] = useState(savedGroups)
  const [isMenuOpen, setMenuOpen] = useState(false)
  const lastPath = useRef(pathname)

  useEffect(() => {
    if (current) setOpen((open) => (open.includes(current) ? open : [...open, current]))
    if (lastPath.current === pathname) return
    // The first page keeps the browser's own focus. After that, it follows the visitor.
    if (lastPath.current !== '/settings') document.getElementById(SETTINGS_TITLE)?.focus()
    lastPath.current = pathname
  }, [current, pathname])

  useEffect(() => save(SAVED, open.join('|')), [open])

  const toggle = (name: string) =>
    setOpen((open) => (open.includes(name) ? open.filter((other) => other !== name) : [...open, name]))

  return (
    <div className="min-[900px]:grid min-[900px]:grid-cols-[15rem_minmax(0,1fr)] min-[900px]:gap-6">
      <div className="mb-4 min-[900px]:mb-0">
        <Button
          className="min-[900px]:hidden"
          aria-expanded={isMenuOpen}
          aria-controls="settings-menu"
          onClick={() => setMenuOpen(!isMenuOpen)}
        >
          <Menu size={16} aria-hidden /> Settings menu
        </Button>
        <nav
          id="settings-menu"
          aria-label="Settings"
          className={`${isMenuOpen ? 'mt-2' : 'hidden'} space-y-1 rounded-lg border border-line bg-card p-2 min-[900px]:sticky min-[900px]:top-6 min-[900px]:mt-0 min-[900px]:block`}
        >
          {settingsGroups.map(({ name, links }, index) => {
            const isOpen = open.includes(name)
            return (
              <div key={name}>
                <button
                  type="button"
                  aria-expanded={isOpen}
                  aria-controls={`settings-group-${index}`}
                  onClick={() => toggle(name)}
                  className="flex w-full items-center justify-between rounded-md px-2.5 py-2 text-left font-semibold hover:bg-subtle"
                >
                  {name}
                  <ChevronDown size={16} aria-hidden className={isOpen ? 'rotate-180' : ''} />
                </button>
                <ul id={`settings-group-${index}`} hidden={!isOpen} className="space-y-0.5 pb-1">
                  {links.map(({ to, label, planned }) => (
                    <li key={to}>
                      <NavLink
                        to={`/settings/${to}`}
                        onClick={() => setMenuOpen(false)}
                        className="flex items-center justify-between gap-2 rounded-md py-1.5 pr-2.5 pl-4 text-muted hover:bg-subtle hover:text-ink aria-[current=page]:bg-subtle aria-[current=page]:font-medium aria-[current=page]:text-ink aria-[current=page]:shadow-[inset_3px_0_0_var(--accent)]"
                      >
                        {label} {planned && <span className="text-xs font-normal text-muted">Planned</span>}
                      </NavLink>
                    </li>
                  ))}
                </ul>
              </div>
            )
          })}
        </nav>
      </div>
      <div className="min-w-0">
        <Outlet />
      </div>
    </div>
  )
}
