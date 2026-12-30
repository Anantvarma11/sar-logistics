import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { useOrgChange } from '@/api/org'
import { cancelReview, completeReview, previewReview, type Outcome, type ReviewDetail } from '@/api/reviews'
import { Confirm } from '@/components/Confirm'
import { FormError } from '@/components/form'
import { Button } from '@/components/ui'
import { plural } from '@/lib/format'
import { RESULT } from './labels'

/** Completing first asks the server what exactly would happen, and shows that. */
export function FinishReview({ review }: { review: ReviewDetail }) {
  const [isCancelling, setCancelling] = useState(false)
  const preview = useMutation({ mutationFn: () => previewReview(review.id) })
  const complete = useOrgChange((removals: string[]) => completeReview(review.id, removals))
  const cancel = useOrgChange(() => cancelReview(review.id))

  if (isCancelling) {
    return (
      <Confirm
        title="Cancel this review"
        effect="Nobody's access changes. The review stays in the list as cancelled and can't be opened again for decisions."
        error={cancel.error}
        isPending={cancel.isPending}
        onCancel={() => setCancelling(false)}
        onConfirm={() => cancel.mutate(undefined)}
      />
    )
  }
  if (preview.data) {
    const removals = preview.data.filter(({ result }) => result === 'removed').map(({ item_id }) => item_id)
    return (
      <Confirm
        title="Complete this review"
        effect={
          removals.length > 0
            ? `${plural(removals.length, 'access', 'accesses')} will be removed at once, all together. The review can't be changed after that.`
            : "Nobody's access changes. The review can't be changed after that."
        }
        error={complete.error}
        isPending={complete.isPending}
        onCancel={() => {
          complete.reset()
          preview.reset()
        }}
        onConfirm={() => complete.mutate(removals)}
      >
        <Outcomes outcomes={preview.data} />
      </Confirm>
    )
  }
  return (
    <div className="space-y-2">
      <FormError error={preview.error} />
      <div className="flex flex-wrap items-center gap-3">
        <Button variant="primary" disabled={!review.can_complete || preview.isPending} onClick={() => preview.mutate()}>
          Complete review
        </Button>
        <Button onClick={() => setCancelling(true)}>Cancel review</Button>
        {!review.can_complete && <p className="text-muted">Decide every line that isn't about you first.</p>}
      </div>
    </div>
  )
}

function Outcomes({ outcomes }: { outcomes: Outcome[] }) {
  if (outcomes.length === 0) return null
  return (
    <ul aria-label="What will happen" className="list-disc space-y-1 pl-5">
      {outcomes.map(({ item_id, user_name, target_name, kind, result, reason }) => (
        <li key={item_id}>
          <span className="font-medium">{result ? RESULT[result] : 'Not reviewed'}:</span> {user_name}, {target_name}{' '}
          {kind}. {reason}
        </li>
      ))}
    </ul>
  )
}
