import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { addUser, useAccessChange } from '@/api/access'
import { Drawer } from '@/components/Drawer'
import { fieldProblems, FormError, TextField, useUnsaved } from '@/components/form'
import { Button } from '@/components/ui'
import { chosenRoles, RolePicker } from './RolePicker'
import { TemporaryPasswordCard } from './TemporaryPasswordCard'

export function AddUserDrawer({ onClose }: { onClose: () => void }) {
  const unsaved = useUnsaved()
  const [problem, setProblem] = useState('')
  const add = useAccessChange(addUser)
  const problems = fieldProblems(add.error)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const text = (name: string) => String(form.get(name))
    const role_ids = chosenRoles(form)
    if (role_ids.length === 0) return setProblem('Choose at least one role.')
    setProblem('')
    add.mutate(
      { display_name: text('display_name'), username: text('username'), job_title: text('job_title'), role_ids },
      { onSuccess: unsaved.clear },
    )
  }

  return (
    <Drawer title="Add user" unsaved={unsaved} onClose={onClose}>
      {add.data ? (
        <>
          <TemporaryPasswordCard made={add.data} onDone={onClose} />
          <p>
            This user can't open a shared dataset yet. Give them, or a team they are in, access under{' '}
            <Link to="/settings/access/projects" className="text-accent underline">
              Project Access
            </Link>
            .
          </p>
        </>
      ) : (
        <form onSubmit={submit} onChange={unsaved.mark} className="space-y-4">
          <TextField name="display_name" label="Display name" problem={problems.display_name} required maxLength={80} />
          <TextField name="username" label="Username" problem={problems.username} required maxLength={64} />
          <TextField name="job_title" label="Job title (optional)" problem={problems.job_title} maxLength={80} />
          <RolePicker />
          <p className="text-muted">
            The app makes a temporary password and shows it once, on the next screen. It doesn't send email.
          </p>
          <FormError error={problem ? new Error(problem) : add.error} />
          <div className="flex justify-end gap-2">
            <Button onClick={() => unsaved.mayLeave() && onClose()}>Cancel</Button>
            <Button type="submit" variant="primary" disabled={add.isPending}>
              {add.isPending ? 'Adding…' : 'Add user'}
            </Button>
          </div>
        </form>
      )}
    </Drawer>
  )
}
