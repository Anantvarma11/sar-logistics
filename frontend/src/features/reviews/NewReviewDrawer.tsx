import { useQuery } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useAccessChange } from '@/api/access'
import { addReview, reviewsQuery, type ReviewDetail, type ReviewScope } from '@/api/reviews'
import { Drawer } from '@/components/Drawer'
import { fieldProblems, FormError, SelectField, TextField, useUnsaved } from '@/components/form'
import { Button } from '@/components/ui'

interface NewReviewDrawerProps {
  onClose: () => void
  onMade: (review: ReviewDetail) => void
}

export function NewReviewDrawer({ onClose, onMade }: NewReviewDrawerProps) {
  const { data } = useQuery(reviewsQuery)
  const [scope, setScope] = useState<ReviewScope>('everyone')
  const unsaved = useUnsaved()
  const add = useAccessChange(addReview)
  const problems = fieldProblems(add.error)
  const targets = scope === 'role' ? data?.roles : data?.projects

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const text = (name: string) => String(form.get(name) ?? '')
    add.mutate(
      { name: text('name'), scope, target_id: text('target_id'), due_date: text('due_date') },
      {
        onSuccess: (review) => {
          unsaved.clear()
          onMade(review)
        },
      },
    )
  }

  return (
    <Drawer
      title="New review"
      subtitle="It copies who has access at this moment. Deactivated accounts are left out."
      unsaved={unsaved}
      onClose={onClose}
    >
      <form onSubmit={submit} onChange={unsaved.mark} className="space-y-4">
        <TextField name="name" label="Name" problem={problems.name} required maxLength={80} />
        <SelectField
          name="scope"
          label="What to review"
          value={scope}
          onChange={(event) => setScope(event.target.value as ReviewScope)}
        >
          <option value="everyone">Everyone, with all roles and projects</option>
          <option value="role">Everyone with one role</option>
          <option value="project">Everyone who can open one project</option>
        </SelectField>
        {scope !== 'everyone' && (
          <SelectField
            key={scope}
            name="target_id"
            label={scope === 'role' ? 'Role' : 'Project'}
            problem={problems.target_id}
            required
          >
            <option value="">Choose</option>
            {targets?.map(({ id, name }) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </SelectField>
        )}
        <TextField name="due_date" label="Due date (optional)" type="date" problem={problems.due_date} />
        <p className="text-muted">The date is only shown. The app doesn't send reminders.</p>
        <FormError error={add.error} />
        <div className="flex justify-end gap-2">
          <Button onClick={() => unsaved.mayLeave() && onClose()}>Cancel</Button>
          <Button type="submit" variant="primary" disabled={add.isPending}>
            {add.isPending ? 'Starting…' : 'Start review'}
          </Button>
        </div>
      </form>
    </Drawer>
  )
}
