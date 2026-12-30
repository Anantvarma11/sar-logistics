import { useState, type FormEvent } from 'react'
import { useAccessChange } from '@/api/access'
import { decideLine, type ReviewDetail, type ReviewLine } from '@/api/reviews'
import { fieldProblems, FormError, TextArea } from '@/components/form'
import { Table, Td, Th } from '@/components/table'
import { Button, SampleTag, Tag } from '@/components/ui'
import { formatTime } from '@/lib/format'
import { RESULT } from './labels'

export function ReviewLines({ review }: { review: ReviewDetail }) {
  const isDone = review.status === 'completed'
  return (
    <Table label="Access to review">
      <thead>
        <tr>
          <Th>Person</Th>
          <Th>Access</Th>
          <Th>Last sign-in then</Th>
          <Th>Decision</Th>
          {isDone && <Th>Result</Th>}
        </tr>
      </thead>
      <tbody>
        {review.lines.map((line) => (
          <tr key={line.id}>
            <Td>
              <span className="font-medium">{line.user_name}</span> <span className="text-muted">{line.username}</span>{' '}
              {line.is_shared && <Tag>Shared</Tag>} {line.is_sample && <SampleTag />}
            </Td>
            <Td>
              {line.target_name} {line.kind}
              {line.through_teams && <span className="block text-muted">Through {line.through_teams}</span>}
            </Td>
            <Td className="whitespace-nowrap">{line.last_sign_in_at ? formatTime(line.last_sign_in_at) : 'Never'}</Td>
            <Td className="min-w-56">
              <Decision line={line} isDone={isDone} />
              {review.can_change && !line.is_mine && <Decide reviewId={review.id} line={line} />}
            </Td>
            {isDone && (
              <Td className="min-w-40">
                {line.result ? RESULT[line.result] : 'Not reviewed'}
                {line.result_reason && <span className="block text-muted">{line.result_reason}</span>}
              </Td>
            )}
          </tr>
        ))}
      </tbody>
    </Table>
  )
}

function Decision({ line, isDone }: { line: ReviewLine; isDone: boolean }) {
  if (!line.decision) {
    if (line.is_mine && !isDone) return <p>Needs another reviewer, because it is about you</p>
    return <p className="text-muted">Not decided</p>
  }
  return (
    <div>
      <span className="font-medium">{line.decision === 'keep' ? 'Keep' : 'Remove'}</span>{' '}
      <span className="text-muted">by {line.decided_by}</span>
      {line.note && <p className="break-words whitespace-pre-wrap">{line.note}</p>}
    </div>
  )
}

function Decide({ reviewId, line }: { reviewId: string; line: ReviewLine }) {
  const [isRemoving, setRemoving] = useState(false)
  const decide = useAccessChange((form: { decision: 'keep' | 'remove'; note?: string }) =>
    decideLine(reviewId, line.id, form),
  )
  const about = `${line.user_name}, ${line.target_name}`
  const id = `note-${line.id}`

  function remove(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const note = String(new FormData(event.currentTarget).get(id))
    decide.mutate({ decision: 'remove', note }, { onSuccess: () => setRemoving(false) })
  }

  if (isRemoving) {
    return (
      <form onSubmit={remove} className="mt-2 space-y-2">
        <TextArea
          name={id}
          label="Why should it go?"
          problem={fieldProblems(decide.error).note}
          defaultValue={line.note ?? ''}
          rows={2}
          maxLength={500}
          required
        />
        <FormError error={decide.error} />
        <div className="flex gap-2">
          <Button type="submit" compact variant="primary" disabled={decide.isPending}>
            Mark for removal
          </Button>
          <Button compact onClick={() => setRemoving(false)}>
            Cancel
          </Button>
        </div>
      </form>
    )
  }
  return (
    <div className="mt-1 space-y-1">
      <FormError error={decide.error} />
      <div className="flex gap-2">
        {line.decision !== 'keep' && (
          <Button
            compact
            aria-label={`Keep: ${about}`}
            disabled={decide.isPending}
            onClick={() => decide.mutate({ decision: 'keep' })}
          >
            Keep
          </Button>
        )}
        <Button compact aria-label={`Remove: ${about}`} onClick={() => setRemoving(true)}>
          {line.decision === 'remove' ? 'Change the note' : 'Remove'}
        </Button>
      </div>
    </div>
  )
}
