import type { FormEvent } from 'react'
import { editUser, setUserRoles, useAccessChange, type UserDetail } from '@/api/access'
import { FormError } from '@/components/form'
import { Button } from '@/components/ui'
import { DetailsForm } from './DetailsForm'
import { chosenRoles, RolePicker } from './RolePicker'

interface FormProps {
  user: UserDetail
  onChange: () => void
  onDone: () => void
}

export function UserDetailsForm({ user, onChange, onDone }: FormProps) {
  const save = useAccessChange((form: Parameters<typeof editUser>[1]) => editUser(user.id, form))
  return (
    <DetailsForm
      details={user}
      save={save}
      onChange={onChange}
      onCancel={onDone}
      onSave={(form) => save.mutate(form, { onSuccess: onDone })}
    />
  )
}

export function UserRolesForm({ user, onChange, onDone }: FormProps) {
  const save = useAccessChange((roles: string[]) => setUserRoles(user.id, roles))

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    save.mutate(chosenRoles(new FormData(event.currentTarget)), { onSuccess: onDone })
  }

  return (
    <form onSubmit={submit} onChange={onChange} className="space-y-4">
      <RolePicker held={user.roles.map((role) => role.id)} />
      <p className="text-muted">The change applies to this user's next click. They don't have to sign in again.</p>
      <FormError error={save.error} />
      <div className="flex justify-end gap-2">
        <Button onClick={onDone}>Cancel</Button>
        <Button type="submit" variant="primary" disabled={save.isPending}>
          {save.isPending ? 'Saving…' : 'Save changes'}
        </Button>
      </div>
    </form>
  )
}
