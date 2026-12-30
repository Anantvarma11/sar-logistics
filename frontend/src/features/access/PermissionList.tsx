import type { HeldPermission } from '@/api/access'

/** Every permission in plain words, with each role that gives it. */
export function PermissionList({ permissions }: { permissions: HeldPermission[] }) {
  if (permissions.length === 0) return <p className="text-muted">Nothing, because no role is set.</p>
  return (
    <ul aria-label="Permissions" className="divide-y divide-line">
      {permissions.map(({ key, label, from_roles }) => (
        <li key={key} className="py-1.5">
          {label}
          <span className="block text-muted">From {from_roles.join(' and ')}</span>
        </li>
      ))}
    </ul>
  )
}
