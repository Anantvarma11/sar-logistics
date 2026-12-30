import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { userQuery, type UserDetail } from '@/api/access'
import { Drawer } from '@/components/Drawer'
import { Facts } from '@/components/Facts'
import { useUnsaved } from '@/components/form'
import { QueryView } from '@/components/QueryView'
import { Card } from '@/components/ui'
import { formatTime } from '@/lib/format'
import { HistoryList } from './HistoryList'
import { PermissionList } from './PermissionList'
import { UserActions } from './UserActions'
import { UserDetailsForm, UserRolesForm } from './UserForms'
import { UserTags } from './UserTags'

export function UserDrawer({ id, onClose }: { id: string; onClose: () => void }) {
  const query = useQuery(userQuery(id))
  const [view, setView] = useState<'details' | 'edit' | 'roles'>('details')
  const unsaved = useUnsaved()

  function showDetails() {
    unsaved.clear()
    setView('details')
  }

  return (
    <Drawer
      title={query.data?.display_name ?? 'User'}
      subtitle={query.data?.username}
      unsaved={unsaved}
      onClose={onClose}
    >
      <QueryView query={query}>
        {(user) => {
          const form = { user, onChange: unsaved.mark, onDone: showDetails }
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
              <Card>
                <h3 className="mb-2 font-semibold">What this user can do</h3>
                <PermissionList permissions={user.permissions} />
              </Card>
              <Card>
                <h3 className="mb-2 font-semibold">Recent activity</h3>
                {user.events.length === 0 && <p className="text-muted">Nothing recorded yet.</p>}
                <HistoryList events={user.events} />
              </Card>
            </>
          )
        }}
      </QueryView>
    </Drawer>
  )
}

function passwordState(user: UserDetail): string {
  if (user.is_sample) return 'None: a sample user can never sign in'
  if (user.is_shared) return 'Shared by several people'
  return user.must_change_password ? 'Temporary, to be changed at the next sign-in' : 'Chosen'
}

function UserFacts({ user }: { user: UserDetail }) {
  const rows: [string, string][] = [
    ['Job title', user.job_title ?? 'Not set'],
    ['Roles', user.roles.map((role) => role.name).join(', ') || 'None'],
    ['Business unit', user.business_unit?.name ?? 'Not set'],
    ['Projects', user.projects.join(', ') || 'None, so no shared dataset opens for this user'],
    ['Active sessions', String(user.active_sessions)],
    ['Last sign-in', user.last_sign_in_at ? formatTime(user.last_sign_in_at) : 'Never'],
    ['Password', passwordState(user)],
    ['Added', formatTime(user.created_at)],
  ]
  if (user.can_see_email) rows.splice(1, 0, ['Contact email (not verified)', user.contact_email ?? 'Not set'])
  return (
    <Card>
      <UserTags user={user} />
      <div className="mt-2">
        <Facts rows={rows} />
      </div>
    </Card>
  )
}
