import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { useCan, type Permission } from '@/api/auth'
import { EmptyState } from '@/components/ui'

/** Explains a page the user can't open, instead of hiding it or showing an error. */
export function Needs({ permission, to, children }: { permission: Permission; to: string; children: ReactNode }) {
  const can = useCan()
  if (can(permission)) return children
  return (
    <EmptyState title="Your account can't open this page">
      It needs permission to {to}. None of your roles gives it.
      <Link to="/settings/access/requests?new=1" className="mt-3 block text-accent underline">
        Request access
      </Link>
    </EmptyState>
  )
}
