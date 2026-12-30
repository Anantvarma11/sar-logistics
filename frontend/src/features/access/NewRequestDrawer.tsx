import { useQuery } from '@tanstack/react-query'
import type { FormEvent } from 'react'
import { requestOptionsQuery, useNewRequest } from '@/api/requests'
import { Drawer } from '@/components/Drawer'
import { fieldProblems, FormError, TextArea, useUnsaved } from '@/components/form'
import { QueryView } from '@/components/QueryView'
import { Button } from '@/components/ui'

interface NewRequestDrawerProps {
  onClose: () => void
  onSent: () => void
}

export function NewRequestDrawer({ onClose, onSent }: NewRequestDrawerProps) {
  const query = useQuery(requestOptionsQuery)
  const send = useNewRequest()
  const unsaved = useUnsaved()

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const [kind, id] = String(form.get('target')).split(':') as [string, string]
    const reason = String(form.get('reason'))
    send.mutate(kind === 'role' ? { role_id: id, reason } : { project_id: id, reason }, {
      onSuccess: () => {
        unsaved.clear()
        onSent()
      },
    })
  }

  return (
    <Drawer
      title="Request access"
      subtitle="Someone who looks after access decides. No email is sent."
      unsaved={unsaved}
      onClose={onClose}
    >
      <QueryView query={query}>
        {({ roles, projects }) => (
          <form onSubmit={submit} onChange={unsaved.mark} className="space-y-4">
            <Targets
              legend="Role"
              options={roles.map((role) => ({ ...role, value: `role:${role.id}`, about: role.allows.join('; ') }))}
            />
            <Targets
              legend="Or a project, to open its datasets"
              options={projects.map((project) => ({
                ...project,
                value: `project:${project.id}`,
                about: project.description ?? 'A group of datasets',
              }))}
            />
            <TextArea
              name="reason"
              label="Why do you need it?"
              problem={fieldProblems(send.error).reason}
              rows={4}
              required
              minLength={10}
              maxLength={500}
            />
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

interface TargetsProps {
  legend: string
  options: { value: string; name: string; about: string; blocked_because: string | null }[]
}

/** Both lists share one name, so only one role or one project can be chosen. */
function Targets({ legend, options }: TargetsProps) {
  if (options.length === 0) return null
  return (
    <fieldset>
      <legend className="mb-1 font-medium">{legend}</legend>
      <div className="divide-y divide-line rounded-md border border-line bg-card">
        {options.map(({ value, name, about, blocked_because }) => (
          <label key={value} className="flex items-start gap-3 px-3 py-2">
            <input
              type="radio"
              name="target"
              value={value}
              required
              disabled={blocked_because !== null}
              className="mt-1 accent-(--accent)"
            />
            <span>
              {name}
              <span className="block text-muted">{blocked_because ?? about}</span>
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}
