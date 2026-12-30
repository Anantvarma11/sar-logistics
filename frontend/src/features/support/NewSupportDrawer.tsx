import { useQuery } from '@tanstack/react-query'
import type { FormEvent } from 'react'
import { meQuery } from '@/api/auth'
import { useNewSupportRequest, type SupportDetail } from '@/api/support'
import { Drawer } from '@/components/Drawer'
import { Field, fieldProblems, FormError, inputLook, TextArea, TextField, useUnsaved } from '@/components/form'
import { Button } from '@/components/ui'
import { CATEGORY } from './labels'

interface NewSupportDrawerProps {
  /** The page the visitor came from, if there was one. */
  from: string | null
  onClose: () => void
  onSent: (sent: SupportDetail) => void
}

export function NewSupportDrawer({ from, onClose, onSent }: NewSupportDrawerProps) {
  const { data: user } = useQuery(meQuery)
  const send = useNewSupportRequest()
  const unsaved = useUnsaved()
  const problems = fieldProblems(send.error)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const text = (name: string) => String(form.get(name))
    send.mutate(
      {
        category: text('category'),
        subject: text('subject'),
        description: text('description'),
        related_page: form.has('attach') ? from : null,
      },
      {
        onSuccess: (sent) => {
          unsaved.clear()
          onSent(sent)
        },
      },
    )
  }

  return (
    <Drawer title="New support request" unsaved={unsaved} onClose={onClose}>
      <form onSubmit={submit} onChange={unsaved.mark} className="space-y-4">
        {user?.is_shared && (
          <p className="rounded-md border border-line bg-subtle px-3 py-2">
            This account is shared, so everyone who uses it sees this request.
          </p>
        )}
        <Field name="category" label="What is it about?" problem={problems.category}>
          <select id="category" name="category" required defaultValue="" className={inputLook}>
            <option value="" disabled>
              Choose
            </option>
            {Object.entries(CATEGORY).map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </Field>
        <TextField name="subject" label="Subject" problem={problems.subject} required maxLength={120} />
        <TextArea
          name="description"
          label="Description"
          problem={problems.description}
          rows={6}
          required
          maxLength={2000}
        />
        {from && (
          <label className="flex items-start gap-3">
            <input type="checkbox" name="attach" className="mt-1 accent-(--accent)" />
            <span>
              Attach the page I came from: {from}
              <span className="block text-muted">Only its address. No figures or names are sent with it.</span>
            </span>
          </label>
        )}
        <FormError error={send.error} />
        <div className="flex justify-end gap-2">
          <Button onClick={() => unsaved.mayLeave() && onClose()}>Cancel</Button>
          <Button type="submit" variant="primary" disabled={send.isPending}>
            {send.isPending ? 'Sending…' : 'Send request'}
          </Button>
        </div>
      </form>
    </Drawer>
  )
}
