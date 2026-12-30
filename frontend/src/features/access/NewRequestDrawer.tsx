import { useQuery } from '@tanstack/react-query'
import type { FormEvent } from 'react'
import { requestableRolesQuery, useNewRequest } from '@/api/requests'
import { Drawer } from '@/components/Drawer'
import { Field, fieldProblems, FormError, useUnsaved } from '@/components/form'
import { QueryView } from '@/components/QueryView'
import { Button } from '@/components/ui'

interface NewRequestDrawerProps {
  onClose: () => void
  onSent: () => void
}

export function NewRequestDrawer({ onClose, onSent }: NewRequestDrawerProps) {
  const query = useQuery(requestableRolesQuery)
  const send = useNewRequest()
  const unsaved = useUnsaved()

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    send.mutate(
      { role_id: String(form.get('role')), reason: String(form.get('reason')) },
      {
        onSuccess: () => {
          unsaved.clear()
          onSent()
        },
      },
    )
  }

  return (
    <Drawer
      title="Request access"
      subtitle="Someone who looks after access decides. No email is sent."
      unsaved={unsaved}
      onClose={onClose}
    >
      <QueryView query={query}>
        {(roles) => (
          <form onSubmit={submit} onChange={unsaved.mark} className="space-y-4">
            <fieldset>
              <legend className="mb-1 font-medium">Role</legend>
              <div className="divide-y divide-line rounded-md border border-line bg-card">
                {roles.map((role) => (
                  <label key={role.id} className="flex items-start gap-3 px-3 py-2">
                    <input
                      type="radio"
                      name="role"
                      value={role.id}
                      required
                      disabled={role.blocked_because !== null}
                      className="mt-1 accent-(--accent)"
                    />
                    <span>
                      {role.name}
                      <span className="block text-muted">{role.blocked_because ?? role.allows.join('; ')}</span>
                    </span>
                  </label>
                ))}
              </div>
            </fieldset>
            <Field name="reason" label="Why do you need it?" problem={fieldProblems(send.error).reason}>
              <textarea
                id="reason"
                name="reason"
                rows={4}
                required
                minLength={10}
                maxLength={500}
                className="w-full rounded-md border border-field bg-card px-3 py-2"
              />
            </Field>
            <FormError error={send.error} />
            <div className="flex justify-end gap-2">
              <Button onClick={() => unsaved.mayLeave() && onClose()}>Cancel</Button>
              <Button type="submit" variant="primary" disabled={send.isPending}>
                {send.isPending ? 'Sending…' : 'Send request'}
              </Button>
            </div>
          </form>
        )}
      </QueryView>
    </Drawer>
  )
}
