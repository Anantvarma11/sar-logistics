import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { userQuery, type UserDetail } from '@/api/access'
import { Drawer } from '@/components/Drawer'
import { useLeaveWarning } from '@/components/form'
import { QueryView } from '@/components/QueryView'
import { Card } from '@/components/ui'
import { formatTime } from '@/lib/format'
import { eventText } from './history'
import { UserActions } from './UserActions'
import { UserDetailsForm, UserRolesForm } from './UserForms'
import { UserTags } from './UserTags'

export function UserDrawer({ id, onClose }: { id: string; onClose: () => void }) {
  const query = useQuery(userQuery(id))
  const [view, setView] = useState<'details' | 'edit' | 'roles'>('details')
  const [hasChanges, setChanges] = useState(false)
  useLeaveWarning(hasChanges)

  function showDetails() {
    setChanges(false)
    setView('details')
  }

  return (
    <Drawer
      title={query.data?.display_name ?? 'User'}
      subtitle={query.data?.username}
      hasChanges={hasChanges}
      onClose={onClose}
    >
      <QueryView query={query}>
        {(user) => {
          const form = { user, onChange: () => setChanges(true), onDone: showDetails }
          if (view === 'edit') return <UserDetailsForm {...form} />
          if (view === 'roles') return <UserRolesForm {...form} />
          return (
            <>
              <UserFacts user={user} />
              {user.locked_because ? (
                <p className="text-muted">{user.locked_because}</p>
              ) : (
                <UserActions user={user} onEdit={() => setView('edit')} onRoles={() => setView('roles')} />
              )}
              <UserPermissions user={user} />
              <UserHistory user={user} />
            </>
          )
        }}
      </QueryView>
    </Drawer>
  )
}

function UserFacts({ user }: { user: UserDetail }) {
  const rows: [string, string][] = [
    ['Job title', user.job_title ?? 'Not set'],
    ['Roles', user.roles.map((role) => role.name).join(', ') || 'None'],
    ['Active sessions', String(user.active_sessions)],
    ['Last sign-in', user.last_sign_in_at ? formatTime(user.last_sign_in_at) : 'Never'],
    ['Password', user.must_change_password ? 'Temporary, to be changed at the next sign-in' : 'Chosen'],
    ['Added', formatTime(user.created_at)],
  ]
  if (user.is_shared) rows[4] = ['Password', 'Shared by several people']
  if (user.is_sample) rows[4] = ['Password', 'None: a sample user can never sign in']
  if (user.can_see_email) rows.splice(1, 0, ['Contact email (not verified)', user.contact_email ?? 'Not set'])
  return (
    <Card>
      <UserTags user={user} />
      <dl className="mt-2 divide-y divide-line">
        {rows.map(([label, value]) => (
          <div key={label} className="flex justify-between gap-4 py-1.5">
            <dt className="text-muted">{label}</dt>
            <dd className="text-right break-words">{value}</dd>
          </div>
        ))}
      </dl>
    </Card>
  )
}

function UserPermissions({ user }: { user: UserDetail }) {
  return (
    <Card>
      <h3 className="mb-2 font-semibold">What this user can do</h3>
      {user.permissions.length === 0 && <p className="text-muted">Nothing, because the user has no roles.</p>}
      <ul aria-label="Permissions" className="divide-y divide-line">
        {user.permissions.map(({ key, label, from_roles }) => (
          <li key={key} className="py-1.5">
            {label}
            <span className="block text-muted">From {from_roles.join(' and ')}</span>
          </li>
        ))}
      </ul>
    </Card>
  )
}

function UserHistory({ user }: { user: UserDetail }) {
  return (
    <Card>
      <h3 className="mb-2 font-semibold">Recent activity</h3>
      {user.events.length === 0 && <p className="text-muted">Nothing recorded yet.</p>}
      <ol aria-label="Recent activity" className="divide-y divide-line">
        {user.events.map((event) => (
          <li key={event.id} className="flex flex-wrap justify-between gap-x-4 py-1.5">
            <span>{eventText(event)}</span>
            <span className="text-muted">
              {formatTime(event.occurred_at)}, {event.actor_label}
            </span>
          </li>
        ))}
      </ol>
    </Card>
  )
}
