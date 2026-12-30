import { useQuery } from '@tanstack/react-query'
import type { FormEvent } from 'react'
import { editUser, setUserRoles, useAccessChange, type UserDetail, type UserEdit } from '@/api/access'
import { useCan } from '@/api/auth'
import { unitsQuery } from '@/api/org'
import { FormError, SelectField } from '@/components/form'
import { Button } from '@/components/ui'
import { DetailsForm } from './DetailsForm'
import { chosenRoles, RolePicker } from './RolePicker'

interface FormProps {
  user: UserDetail
  onChange: () => void
  onDone: () => void
}

export function UserDetailsForm({ user, onChange, onDone }: FormProps) {
  const save = useAccessChange((form: UserEdit) => editUser(user.id, form))
  const canSeeUnits = useCan()('org.view')
  return (
    <DetailsForm
      details={user}
      save={save}
      onChange={onChange}
      onCancel={onDone}
      onSave={(form) => save.mutate(form, { onSuccess: onDone })}
    >
      {canSeeUnits && <UnitField current={user.business_unit} />}
    </DetailsForm>
  )
}

function UnitField({ current }: { current: UserDetail['business_unit'] }) {
  const { data: units = [] } = useQuery(unitsQuery)
  // The one the user has stays in the list, even when it was deactivated since.
  const others = units.filter((unit) => unit.is_active && unit.id !== current?.id)
  return (
    <SelectField name="business_unit_id" label="Business unit (optional)" defaultValue={current?.id ?? ''}>
      <option value="">Not set</option>
      {[...(current ? [current] : []), ...others].map(({ id, name }) => (
        <option key={id} value={id}>
          {name}
        </option>
      ))}
    </SelectField>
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
