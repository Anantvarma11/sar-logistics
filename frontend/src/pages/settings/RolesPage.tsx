import { useQuery } from '@tanstack/react-query'
import { Check, Lock } from 'lucide-react'
import { Fragment, useState } from 'react'
import { deleteRole, rolesQuery, useAccessChange, type Role, type RoleList } from '@/api/access'
import { useCan } from '@/api/auth'
import { Confirm } from '@/components/Confirm'
import { QueryView } from '@/components/QueryView'
import { Table, Td, Th } from '@/components/table'
import { Button } from '@/components/ui'
import { byArea, RoleDrawer } from '@/features/access/RoleDrawer'
import { SettingsFrame } from '@/layout/SettingsFrame'
import { formatCount } from '@/lib/format'

export function RolesPage() {
  const query = useQuery({ ...rolesQuery, enabled: useCan()('access.view') })
  const [form, setForm] = useState<{ role?: Role } | null>(null)
  return (
    <SettingsFrame
      title="Roles & Permissions"
      purpose="A role is a set of permissions. A user can hold several, and gets everything they allow."
      needs={{ permission: 'access.view', to: 'see roles' }}
      manage="roles.manage"
      action={
        <Button variant="primary" onClick={() => setForm({})}>
          Create role
        </Button>
      }
    >
      <QueryView query={query}>
        {(list) => (
          <div className="space-y-6">
            <Roles list={list} onEdit={(role) => setForm({ role })} />
            <PermissionGrid list={list} />
            {form && <RoleDrawer list={list} role={form.role} onClose={() => setForm(null)} />}
          </div>
        )}
      </QueryView>
    </SettingsFrame>
  )
}

function Roles({ list, onEdit }: { list: RoleList; onEdit: (role: Role) => void }) {
  const canManage = useCan()('roles.manage')
  const [deleting, setDeleting] = useState<Role | null>(null)
  const remove = useAccessChange(deleteRole)
  return (
    <div className="space-y-3">
      <Table label="Roles">
        <thead>
          <tr>
            <Th>Role</Th>
            <Th numeric>Users</Th>
            <Th>Kind</Th>
            {canManage && <Th>Actions</Th>}
          </tr>
        </thead>
        <tbody>
          {list.roles.map((role) => (
            <tr key={role.id}>
              <Td>
                <span className="font-medium">{role.name}</span>
                <span className="block text-muted">{role.description}</span>
              </Td>
              <Td numeric>{formatCount(role.users)}</Td>
              <Td className="whitespace-nowrap">
                {role.is_system ? (
                  <span className="inline-flex items-center gap-1.5">
                    <Lock size={14} aria-hidden /> Built-in, locked
                  </span>
                ) : (
                  'Custom'
                )}
              </Td>
              {canManage && (
                <Td className="whitespace-nowrap">
                  {!role.is_system && (
                    <span className="flex gap-2">
                      <Button compact aria-label={`Edit ${role.name}`} onClick={() => onEdit(role)}>
                        Edit
                      </Button>
                      <Button
                        compact
                        aria-label={`Delete ${role.name}`}
                        disabled={role.users > 0}
                        title={role.users > 0 ? 'People hold this role. Give them another one first.' : undefined}
                        onClick={() => {
                          remove.reset()
                          setDeleting(role)
                        }}
                      >
                        Delete
                      </Button>
                    </span>
                  )}
                </Td>
              )}
            </tr>
          ))}
        </tbody>
      </Table>
      {deleting && (
        <Confirm
          title={`Delete ${deleting.name}`}
          effect="Nobody holds this role, so nobody loses access. It can't be brought back."
          error={remove.error}
          isPending={remove.isPending}
          onCancel={() => setDeleting(null)}
          onConfirm={() => remove.mutate(deleting.id, { onSuccess: () => setDeleting(null) })}
        />
      )}
      <p className="text-muted">
        Built-in roles are locked so that a known, working set always exists. A role can be deleted only when nobody
        holds it.
      </p>
    </div>
  )
}

function PermissionGrid({ list }: { list: RoleList }) {
  return (
    <section className="space-y-3">
      <h2 className="font-semibold">What each role allows</h2>
      <Table label="Permissions of each role">
        <thead>
          <tr>
            <Th>Permission</Th>
            {list.roles.map((role) => (
              <Th key={role.id} className="text-center">
                {role.name}
              </Th>
            ))}
          </tr>
        </thead>
        <tbody>
          {byArea(list.permissions).map(([area, permissions]) => (
            <Fragment key={area}>
              <tr>
                <th
                  scope="colgroup"
                  colSpan={list.roles.length + 1}
                  className="border-b border-line bg-subtle px-3 py-(--row) text-left font-semibold"
                >
                  {area}
                </th>
              </tr>
              {permissions.map(({ key, label }) => (
                <tr key={key}>
                  <Td className="min-w-60">{label}</Td>
                  {list.roles.map((role) => (
                    <Td key={role.id} className="text-center">
                      {role.permissions.includes(key) ? (
                        <>
                          <Check size={16} aria-hidden className="inline text-good" />
                          <span className="sr-only">Yes</span>
                        </>
                      ) : (
                        <span className="text-muted">
                          <span aria-hidden>–</span>
                          <span className="sr-only">No</span>
                        </span>
                      )}
                    </Td>
                  ))}
                </tr>
              ))}
            </Fragment>
          ))}
        </tbody>
      </Table>
    </section>
  )
}
