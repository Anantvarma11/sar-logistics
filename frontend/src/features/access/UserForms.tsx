import type { FormEvent, ReactNode } from 'react'
import { editUser, setUserRoles, useAccessChange, type UserDetail } from '@/api/access'
import { fieldProblems, FormError, TextField } from '@/components/form'
import { Button } from '@/components/ui'
import { chosenRoles, RolePicker } from './RolePicker'

interface FormProps {
  user: UserDetail
  onChange: () => void
  onDone: () => void
}

export function UserDetailsForm({ user, onChange, onDone }: FormProps) {
  const save = useAccessChange((form: Parameters<typeof editUser>[1]) => editUser(user.id, form))
  const problems = fieldProblems(save.error)
  return (
    <SaveForm
      save={save}
      onChange={onChange}
      onCancel={onDone}
      onSave={(form) => {
        const text = (name: string) => String(form.get(name))
        save.mutate(
          { display_name: text('display_name'), job_title: text('job_title'), contact_email: text('contact_email') },
          { onSuccess: onDone },
        )
      }}
    >
      <TextField
        name="display_name"
        label="Display name"
        problem={problems.display_name}
        defaultValue={user.display_name}
        required
        maxLength={80}
      />
      <TextField
        name="job_title"
        label="Job title (optional)"
        problem={problems.job_title}
        defaultValue={user.job_title ?? ''}
        maxLength={80}
      />
      <TextField
        name="contact_email"
        label="Contact email (optional)"
        problem={problems.contact_email}
        defaultValue={user.contact_email ?? ''}
        maxLength={200}
      />
      <p className="text-muted">The app never verifies this address or writes to it.</p>
    </SaveForm>
  )
}

export function UserRolesForm({ user, onChange, onDone }: FormProps) {
  const save = useAccessChange((roles: string[]) => setUserRoles(user.id, roles))
  return (
    <SaveForm
      save={save}
      onChange={onChange}
      onCancel={onDone}
      onSave={(form) => save.mutate(chosenRoles(form), { onSuccess: onDone })}
    >
      <RolePicker held={user.roles.map((role) => role.id)} />
      <p className="text-muted">The change applies to this user's next click. They don't have to sign in again.</p>
    </SaveForm>
  )
}

interface SaveFormProps {
  save: { isPending: boolean; error: Error | null }
  onChange: () => void
  onCancel: () => void
  onSave: (form: FormData) => void
  children: ReactNode
}

function SaveForm({ save, onChange, onCancel, onSave, children }: SaveFormProps) {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onSave(new FormData(event.currentTarget))
  }
  return (
    <form onSubmit={submit} onChange={onChange} className="space-y-4">
      {children}
      <FormError error={save.error} />
      <div className="flex justify-end gap-2">
        <Button onClick={onCancel}>Cancel</Button>
        <Button type="submit" variant="primary" disabled={save.isPending}>
          {save.isPending ? 'Saving…' : 'Save changes'}
        </Button>
      </div>
    </form>
  )
}
