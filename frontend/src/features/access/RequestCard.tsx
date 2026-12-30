import { useState, type FormEvent } from 'react'
import { useDecide, type AccessRequest, type RequestStatus } from '@/api/requests'
import { Field, fieldProblems, FormError } from '@/components/form'
import { Button, Card, SampleTag, Tag } from '@/components/ui'
import { formatTime } from '@/lib/format'

export const REQUEST_STATUS: Record<RequestStatus, string> = {
  pending: 'Pending',
  in_progress: 'In Progress',
  approved: 'Approved',
  rejected: 'Rejected',
}

const LOOK: Record<RequestStatus, string> = {
  pending: 'border-field',
  in_progress: 'border-accent text-accent',
  approved: 'border-good text-good',
  rejected: 'border-field text-muted',
}

export function RequestCard({ request }: { request: AccessRequest }) {
  const who = request.is_mine ? 'You' : request.requester_name
  return (
    <Card role="article" aria-label={`${request.target_name}, ${who}`} className="space-y-2">
      <header className="flex flex-wrap items-center gap-2">
        <h3 className="font-semibold">
          {request.target_name} {request.kind}
        </h3>
        <Tag look={LOOK[request.status]}>{REQUEST_STATUS[request.status]}</Tag>
        {request.is_sample && <SampleTag />}
      </header>
      <p className="break-words whitespace-pre-wrap">{request.reason}</p>
      <ul className="text-muted">
        <li>
          {who} asked on {formatTime(request.created_at)}
        </li>
        {request.started_at && <li>Review started on {formatTime(request.started_at)}</li>}
        {request.decided_at && (
          <li>
            {REQUEST_STATUS[request.status]} on {formatTime(request.decided_at)}
          </li>
        )}
        {request.handled_by && <li>Handled by {request.handled_by}</li>}
      </ul>
      {request.decision_note && (
        <p className="break-words whitespace-pre-wrap">
          <span className="font-medium">Note:</span> {request.decision_note}
        </p>
      )}
      {request.can_decide && <Decide request={request} />}
    </Card>
  )
}

function Decide({ request }: { request: AccessRequest }) {
  const decide = useDecide(request.id)
  const [action, setAction] = useState<'approve' | 'reject' | null>(null)
  const id = `note-${request.id}`

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (action) decide.mutate({ action, note: String(new FormData(event.currentTarget).get(id)) })
  }

  if (request.status === 'pending') {
    return (
      <div className="space-y-2">
        <FormError error={decide.error} />
        <Button variant="primary" disabled={decide.isPending} onClick={() => decide.mutate({ action: 'start' })}>
          Start review
        </Button>
      </div>
    )
  }
  if (!action) {
    return (
      <div className="flex gap-2">
        <Button variant="primary" onClick={() => setAction('approve')}>
          Approve
        </Button>
        <Button onClick={() => setAction('reject')}>Reject</Button>
      </div>
    )
  }
  return (
    <form onSubmit={submit} className="space-y-3 border-t border-line pt-3">
      {action === 'approve' && (
        <p>
          {request.requester_name} gets the {request.target_name} {request.kind} at once, without signing in again.
        </p>
      )}
      <Field
        name={id}
        label={action === 'approve' ? 'Note (optional)' : 'Why not?'}
        problem={fieldProblems(decide.error).note}
      >
        <textarea
          id={id}
          name={id}
          rows={2}
          maxLength={500}
          required={action === 'reject'}
          className="w-full rounded-md border border-field bg-card px-3 py-2"
        />
      </Field>
      <FormError error={decide.error} />
      <div className="flex gap-2">
        <Button type="submit" variant="primary" disabled={decide.isPending}>
          {action === 'approve' ? 'Yes, approve' : 'Yes, reject'}
        </Button>
        <Button
          onClick={() => {
            decide.reset()
            setAction(null)
          }}
        >
          Cancel
        </Button>
      </div>
    </form>
  )
}
