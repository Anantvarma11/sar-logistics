import { NavLink, Outlet, useSearchParams } from 'react-router'
import { navigation } from './navigation'
import { ProfileMenu } from './ProfileMenu'

/** A sidebar on wide screens. On phones, the same links sit in a bar at the bottom. */
export function AppLayout() {
  // Moving between pages keeps showing the dataset the user opened.
  const batch = useSearchParams()[0].get('batch')
  return (
    <div className="min-h-dvh lg:pl-56">
      <a
        href="#content"
        className="sr-only z-30 rounded bg-card px-3 py-2 focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        Skip to content
      </a>
      <div className="sticky top-0 z-20 flex items-center justify-between border-b border-side-line bg-side p-3 text-side-ink lg:fixed lg:inset-y-0 lg:left-0 lg:w-56 lg:flex-col lg:items-stretch lg:border-r lg:border-b-0 dark:border-transparent">
        <div className="flex items-center gap-2.5 font-semibold lg:mb-6 lg:px-2 lg:pt-2">
          <img src="/icon.svg" alt="" className="size-7" /> SAR Logistics
        </div>
        <nav
          aria-label="Main"
          className="fixed inset-x-0 bottom-0 flex justify-around border-t border-side-line bg-side p-1 lg:static lg:flex-1 lg:flex-col lg:justify-start lg:gap-1 lg:border-0 lg:p-0"
        >
          {navigation.map(({ to, label, icon: Icon, showsDataset }) => (
            <NavLink
              key={to}
              to={{ pathname: to, search: showsDataset && batch ? `?batch=${batch}` : '' }}
              end={to === '/'}
              className="flex flex-col items-center gap-1 rounded-md px-2 py-1.5 text-xs text-side-muted hover:bg-side-hover aria-[current=page]:bg-side-active aria-[current=page]:font-medium aria-[current=page]:text-side-ink aria-[current=page]:shadow-[inset_0_-3px_0_var(--side-mark)] lg:flex-row lg:gap-3 lg:px-3 lg:py-2 lg:text-sm lg:aria-[current=page]:shadow-[inset_3px_0_0_var(--side-mark)]"
            >
              <Icon size={18} aria-hidden /> {label}
            </NavLink>
          ))}
        </nav>
        <ProfileMenu />
      </div>
      <main id="content" className="mx-auto max-w-[1400px] p-4 pb-24 lg:p-6">
        <Outlet />
      </main>
    </div>
  )
}
