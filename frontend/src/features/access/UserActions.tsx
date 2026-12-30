import { useState } from 'react'
import {
  resetPassword,
  setActive,
  signOutEverywhere,
  useAccessChange,
  type TemporaryPassword,
  type UserDetail,
} from '@/api/access'
import { Confirm } from '@/components/Confirm'
import { Button } from '@/components/ui'
import { plural } from '@/lib/format'
import { TemporaryPasswordCard } from './TemporaryPasswordCard'

type Action = 'reset' | 'sign-out' | 'deactivate' | 'reactivate'

interface UserActionsProps {
  user: UserDetail
  onEdit: () => void
  onRoles: () => void
}

export function UserActions({ user, onEdit, onRoles }: UserActionsProps) {
  const [asking, setAsking] = useState<Action | null>(null)
  const [password, setPassword] = useState<TemporaryPassword | null>(null)
  const [done, setDone] = useState('')

  const change = useAccessChange(async (action: Action) => {
    if (action === 'reset') setPassword(await resetPassword(user.id))
    else if (action === 'sign-out') setDone(`${plural((await signOutEverywhere(user.id)).ended, 'session')} ended.`)
    else await setActive(user.id, action === 'reactivate')
  })

  const sessions = `Every session ends at once (${user.active_sessions} now).`
  const nextPassword = user.is_shared
    ? 'Everyone who uses this shared account will need the new password.'
    : 'The new one is temporary, and they must replace it when they sign in.'
  const actions: Record<Action, { title: string; effect: string }> = {
    reset: { title: 'Reset password', effect: `The current password stops working. ${sessions} ${nextPassword}` },
    'sign-out': { title: 'Sign out everywhere', effect: `${sessions} They can sign in again with the same password.` },
    deactivate: {
      title: 'Deactivate',
      effect: `${sessions} They can't sign in until the account is reactivated. Their work and history stay.`,
    },
    reactivate: { title: 'Reactivate', effect: 'They can sign in again with the same password and roles.' },
  }

  if (password) return <TemporaryPasswordCard made={password} onDone={() => setPassword(null)} />
  if (asking) {
    return (
      <Confirm
        {...actions[asking]}
        error={change.error}
        isPending={change.isPending}
        onCancel={() => setAsking(null)}
        onConfirm={() => change.mutate(asking, { onSuccess: () => setAsking(null) })}
      />
    )
  }

  const offered: Action[] = [user.is_active ? 'deactivate' : 'reactivate']
  // A sample user can never sign in, so there is nothing to reset or end.
  if (!user.is_sample) offered.unshift('reset', 'sign-out')
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button onClick={onEdit}>Edit</Button>
      <Button onClick={onRoles}>Change roles</Button>
      {offered.map((action) => (
        <Button
          key={action}
          onClick={() => {
            change.reset()
            setDone('')
            setAsking(action)
          }}
        >
          {actions[action].title}
        </Button>
      ))}
      {done && <p role="status">{done}</p>}
    </div>
  )
}
