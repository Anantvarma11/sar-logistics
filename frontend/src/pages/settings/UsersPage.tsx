import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { usersQuery, type UserRow } from '@/api/access'
import { inputLook } from '@/components/form'
import { QueryView } from '@/components/QueryView'
import { Table, Td, Th } from '@/components/table'
import { Button, EmptyState } from '@/components/ui'
import { AddUserDrawer } from '@/features/access/AddUserDrawer'
import { UserDrawer } from '@/features/access/UserDrawer'
import { UserTags } from '@/features/access/UserTags'
import { SettingsFrame } from '@/layout/SettingsFrame'
import { formatTime, plural } from '@/lib/format'

export function UsersPage() {
  const [isAdding, setAdding] = useState(false)
  return (
    <SettingsFrame
      title="Users"
      purpose="Who can sign in, and what each person can do."
      needs={{ permission: 'access.view', to: 'see users' }}
      manage="users.manage"
      action={
        <Button variant="primary" onClick={() => setAdding(true)}>
          Add user
        </Button>
      }
    >
      <UserList />
      {isAdding && <AddUserDrawer onClose={() => setAdding(false)} />}
    </SettingsFrame>
  )
}

function UserList() {
  const query = useQuery(usersQuery)
  const [filters, setFilters] = useState({ text: '', role: '', status: '' })
  const [openId, setOpenId] = useState<string | null>(null)
  const set = (name: keyof typeof filters) => (event: { target: { value: string } }) =>
    setFilters({ ...filters, [name]: event.target.value })

  return (
    <QueryView query={query}>
      {({ users }) => {
        const shown = users.filter((user) => matches(user, filters))
        const roles = [...new Set(users.flatMap((user) => user.roles.map((role) => role.name)))].sort()
        return (
          <div className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_11rem_11rem]">
              <input
                type="search"
                aria-label="Search users"
                placeholder="Search by name, username or job title"
                value={filters.text}
                onChange={set('text')}
                className={inputLook}
              />
              <select aria-label="Role" value={filters.role} onChange={set('role')} className={inputLook}>
                <option value="">All roles</option>
                {roles.map((role) => (
                  <option key={role}>{role}</option>
                ))}
              </select>
              <select aria-label="Status" value={filters.status} onChange={set('status')} className={inputLook}>
                <option value="">Any status</option>
                <option value="active">Active</option>
                <option value="deactivated">Deactivated</option>
              </select>
            </div>
            <p role="status" className="text-muted">
              {shown.length === users.length
                ? plural(users.length, 'user')
                : `${shown.length} of ${plural(users.length, 'user')}`}
            </p>
            {shown.length === 0 ? (
              <EmptyState title="No users match">Change the search or the filters.</EmptyState>
            ) : (
              <UserTable users={shown} onOpen={setOpenId} />
            )}
            <p className="text-muted">Staff records can't sync automatically, because no HR system is connected.</p>
            {openId && <UserDrawer id={openId} onClose={() => setOpenId(null)} />}
          </div>
        )
      }}
    </QueryView>
  )
}

function matches(user: UserRow, { text, role, status }: { text: string; role: string; status: string }) {
  const words = `${user.display_name} ${user.username} ${user.job_title ?? ''}`.toLowerCase()
  return (
    words.includes(text.trim().toLowerCase()) &&
    (!role || user.roles.some(({ name }) => name === role)) &&
    (!status || user.is_active === (status === 'active'))
  )
}

function UserTable({ users, onOpen }: { users: UserRow[]; onOpen: (id: string) => void }) {
  return (
    <Table label="Users">
      <thead>
        <tr>
          <Th>Name</Th>
          <Th>Username</Th>
          <Th>Roles</Th>
          <Th>Status</Th>
          <Th>Last sign-in</Th>
        </tr>
      </thead>
      <tbody>
        {users.map((user) => (
          <tr key={user.id}>
            <Td>
              <button
                type="button"
                onClick={() => onOpen(user.id)}
                className="text-left font-medium text-accent underline"
              >
                {user.display_name}
              </button>
              {user.job_title && <span className="block text-muted">{user.job_title}</span>}
            </Td>
            <Td>{user.username}</Td>
            <Td>{user.roles.map((role) => role.name).join(', ') || 'None'}</Td>
            <Td>
              <UserTags user={user} />
            </Td>
            <Td className="whitespace-nowrap">{user.last_sign_in_at ? formatTime(user.last_sign_in_at) : 'Never'}</Td>
          </tr>
        ))}
      </tbody>
    </Table>
  )
}
