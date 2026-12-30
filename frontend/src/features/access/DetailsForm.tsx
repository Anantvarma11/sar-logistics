import type { FormEvent, ReactNode } from 'react'
import { fieldProblems, FormError, TextField } from '@/components/form'
import { Button } from '@/components/ui'

interface Details {
  display_name: string
  job_title: string
  contact_email: string
  business_unit_id?: string
}

interface DetailsFormProps {
  details: { display_name: string; job_title: string | null; contact_email: string | null }
  save: { isPending: boolean; error: Error | null }
  onChange: () => void
  onCancel: () => void
  onSave: (details: Details) => void
  /** More fields, for administrators. */
  children?: ReactNode
}

/** Used by administrators for other people, and by everyone for themselves. */
export function DetailsForm({ details, save, onChange, onCancel, onSave, children }: DetailsFormProps) {
  const problems = fieldProblems(save.error)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onSave(Object.fromEntries(new FormData(event.currentTarget)) as unknown as Details)
  }

  return (
    <form onSubmit={submit} onChange={onChange} className="space-y-4">
      <TextField
        name="display_name"
        label="Display name"
        problem={problems.display_name}
        defaultValue={details.display_name}
        required
        maxLength={80}
      />
      <TextField
        name="job_title"
        label="Job title (optional)"
        problem={problems.job_title}
        defaultValue={details.job_title ?? ''}
        maxLength={80}
      />
      <TextField
        name="contact_email"
        label="Contact email (optional)"
        problem={problems.contact_email}
        defaultValue={details.contact_email ?? ''}
        maxLength={200}
      />
      <p className="text-muted">The app never verifies this address or writes to it.</p>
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
