import type { ReactNode } from 'react'
import { useCan, type Permission } from '@/api/auth'
import { Tag } from '@/components/ui'
import { Needs } from '@/features/auth/Needs'

export const SETTINGS_TITLE = 'settings-title'

interface SettingsFrameProps {
  title: string
  purpose: string
  /** What the visitor needs to see the page at all. */
  needs?: { permission: Permission; to: string }
  /** What the visitor needs to change anything. Without it, the page says "View only". */
  manage?: Permission
  /** The main button, shown only to people who can change things. */
  action?: ReactNode
  children: ReactNode
}

/** Every settings page looks the same: title, purpose, main action, then the content. */
export function SettingsFrame({ title, purpose, needs, manage, action, children }: SettingsFrameProps) {
  const can = useCan()
  const canSee = !needs || can(needs.permission)
  const canManage = !manage || can(manage)
  return (
    <>
      <header className="mb-5 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1 basis-72">
          <h1 id={SETTINGS_TITLE} tabIndex={-1} className="text-xl font-semibold">
            {title}
          </h1>
          <p className="mt-1 text-muted">{purpose}</p>
        </div>
        {canSee && (canManage ? action : <Tag>View only</Tag>)}
      </header>
      {needs ? <Needs {...needs}>{children}</Needs> : children}
    </>
  )
}
