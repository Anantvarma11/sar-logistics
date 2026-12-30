import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CircleUser } from 'lucide-react'
import { Link, useLocation, useNavigate } from 'react-router'
import { logOut, meQuery } from '@/api/auth'
import { Button } from '@/components/ui'
import { ThemeSwitch } from './ThemeSwitch'

/** The browser's own popover closes on Escape or an outside click, and returns the focus. */
export function ProfileMenu() {
  const { data: user } = useQuery(meQuery)
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const signOut = useMutation({
    mutationFn: logOut,
    onSuccess: () => {
      // Clearing the data means the Back button has nothing left to show.
      queryClient.clear()
      void navigate('/login', { replace: true })
    },
  })

  return (
    <>
      <button
        type="button"
        popoverTarget="profile"
        className="flex items-center gap-2 rounded-md px-2.5 py-2 text-left text-side-ink hover:bg-side-hover lg:w-full"
      >
        <CircleUser size={20} aria-hidden />
        <span className="max-w-40 truncate">{user?.display_name}</span>
      </button>
      <div
        id="profile"
        popover="auto"
        // A link changes only the page inside the layout, so the menu has to be told to close.
        onClick={(event) => (event.target as Element).closest('a') && event.currentTarget.hidePopover()}
        className="fixed inset-auto top-14 right-3 m-0 w-72 space-y-3 rounded-lg border border-line bg-card p-4 text-ink shadow-lg lg:top-auto lg:right-auto lg:bottom-16 lg:left-3"
      >
        <p className="font-semibold">{user?.display_name}</p>
        <ThemeSwitch />
        <Link to="/profile" className="block hover:underline">
          My Profile
        </Link>
        <Link to="/settings/help" className="block hover:underline">
          Help
        </Link>
        <Link to="/settings/support" state={{ from: pathname }} className="block hover:underline">
          Support
        </Link>
        {signOut.isError && (
          <p role="alert" className="text-bad">
            You are still signed in. {signOut.error.message}
          </p>
        )}
        <Button className="w-full" onClick={() => signOut.mutate()} disabled={signOut.isPending}>
          {signOut.isPending ? 'Signing out…' : 'Sign Out'}
        </Button>
      </div>
    </>
  )
}
