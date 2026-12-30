import { useState } from 'react'
import { editProfile, signOutOthers, useProfileChange, type Profile } from '@/api/profile'
import { Confirm } from '@/components/Confirm'
import { Facts } from '@/components/Facts'
import { FormError, useUnsaved } from '@/components/form'
import { Button, Card } from '@/components/ui'
import { DetailsForm } from '@/features/access/DetailsForm'
import { ChangePasswordForm } from '@/features/auth/ChangePasswordForm'
import { formatTime, plural } from '@/lib/format'

export function OverviewTab({ profile }: { profile: Profile }) {
  return (
    <div className="grid items-start gap-4 lg:grid-cols-2">
      <Details profile={profile} />
      {!profile.is_shared && (
        <div className="grid gap-4">
          <Password />
          <Sessions profile={profile} />
        </div>
      )}
    </div>
  )
}

function Details({ profile }: { profile: Profile }) {
  const [isEditing, setEditing] = useState(false)
  const unsaved = useUnsaved()
  const save = useProfileChange(editProfile)

  function close() {
    unsaved.clear()
    setEditing(false)
    save.reset()
  }

  if (isEditing) {
    return (
      <Card>
        <h2 className="mb-3 font-semibold">Edit your details</h2>
        <DetailsForm
          details={profile}
          save={save}
          onChange={unsaved.mark}
          onCancel={close}
          onSave={(form) => save.mutate(form, { onSuccess: close })}
        />
      </Card>
    )
  }
  return (
    <Card>
      <header className="mb-2 flex items-center justify-between gap-3">
        <h2 className="font-semibold">Your details</h2>
        {!profile.is_shared && <Button onClick={() => setEditing(true)}>Edit</Button>}
      </header>
      <Facts
        rows={[
          ['Display name', profile.display_name],
          ['Username', profile.username],
          ['Job title', profile.job_title ?? 'Not set'],
          ['Contact email (not verified)', profile.contact_email ?? 'Not set'],
          ['Roles', profile.roles.map((role) => role.name).join(', ') || 'None'],
          ['Member since', formatTime(profile.created_at)],
          ['Last sign-in', profile.last_sign_in_at ? formatTime(profile.last_sign_in_at) : 'Never'],
        ]}
      />
      {profile.is_shared && (
        <p className="mt-3 text-muted">
          This account is shared, so its details and password can only be changed by an administrator.
        </p>
      )}
    </Card>
  )
}

function Password() {
  const [isOpen, setOpen] = useState(false)
  const [isDone, setDone] = useState(false)
  return (
    <Card className="space-y-3">
      <h2 className="font-semibold">Password</h2>
      {isDone && <p role="status">Your password was changed, and your other sessions ended.</p>}
      {isOpen ? (
        <ChangePasswordForm
          onDone={() => {
            setOpen(false)
            setDone(true)
          }}
        />
      ) : (
        <Button
          onClick={() => {
            setDone(false)
            setOpen(true)
          }}
        >
          Change password
        </Button>
      )}
    </Card>
  )
}

function Sessions({ profile }: { profile: Profile }) {
  const [isAsking, setAsking] = useState(false)
  const end = useProfileChange(signOutOthers)
  const others = plural(profile.other_sessions, 'other session')
  if (isAsking) {
    return (
      <Confirm
        title="Sign out other sessions"
        effect={`${others} will end at once. You stay signed in here.`}
        error={end.error}
        isPending={end.isPending}
        onCancel={() => setAsking(false)}
        onConfirm={() => end.mutate(undefined, { onSuccess: () => setAsking(false) })}
      />
    )
  }
  return (
    <Card className="space-y-3">
      <h2 className="font-semibold">Sessions</h2>
      <p role="status">
        {end.data && `${plural(end.data.ended, 'session')} ended. `}
        You are signed in here{profile.other_sessions > 0 ? `, and in ${others}` : ' only'}.
      </p>
      {profile.other_sessions > 0 && <Button onClick={() => setAsking(true)}>Sign out other sessions</Button>}
      <FormError error={end.error} />
    </Card>
  )
}
