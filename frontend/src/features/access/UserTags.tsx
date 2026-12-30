import type { UserRow } from '@/api/access'
import { SampleTag, Tag } from '@/components/ui'

export function UserTags({ user }: { user: Pick<UserRow, 'is_active' | 'is_shared' | 'is_sample'> }) {
  return (
    <span className="inline-flex flex-wrap gap-1.5">
      {user.is_active ? <Tag look="border-good text-good">Active</Tag> : <Tag>Deactivated</Tag>}
      {user.is_shared && <Tag look="border-warn text-warn">Shared</Tag>}
      {user.is_sample && <SampleTag />}
    </span>
  )
}
