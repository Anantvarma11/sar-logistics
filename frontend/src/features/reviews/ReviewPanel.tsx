import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { reportAddress, reviewQuery, type ReviewDetail } from '@/api/reviews'
import { QueryView } from '@/components/QueryView'
import { Card, linkButton, Tag } from '@/components/ui'
import { formatDate, formatTime } from '@/lib/format'
import { FinishReview } from './FinishReview'
import { REVIEW_STATUS, scopeText } from './labels'
import { ReviewLines } from './ReviewLines'

export function ReviewPanel({ id }: { id: string }) {
  const query = useQuery(reviewQuery(id))
  return (
    <div className="space-y-4">
      <Link to="/settings/security/reviews" className="inline-block text-accent underline">
        All reviews
      </Link>
      <QueryView query={query}>
        {(review) => (
          <>
            <Summary review={review} />
            {review.can_change && <FinishReview review={review} />}
            <ReviewLines review={review} />
          </>
        )}
      </QueryView>
    </div>
  )
}

function Summary({ review }: { review: ReviewDetail }) {
  return (
    <Card className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="flex flex-wrap items-center gap-2 font-semibold break-words">
          {review.name} <Tag>{REVIEW_STATUS[review.status]}</Tag>
        </h2>
        {review.status === 'completed' && (
          <a href={reportAddress(review.id)} download className={linkButton('secondary')}>
            Download CSV
          </a>
        )}
      </div>
      <p className="text-muted">
        {scopeText(review)}, as it was on {formatTime(review.created_at)}. Started by {review.created_by}.
        {review.due_date && ` Due ${formatDate(review.due_date)}.`}
        {review.completed_at && ` Completed on ${formatTime(review.completed_at)}.`}
      </p>
      <div className="flex items-center gap-3">
        {/* Not <progress>: browsers draw an empty one so dark that it looks full. */}
        <div aria-hidden className="h-2 w-40 overflow-hidden rounded-full border border-field">
          <div className="h-full bg-accent" style={{ width: `${(100 * review.decided) / review.items}%` }} />
        </div>
        {review.decided} of {review.items} decided
      </div>
    </Card>
  )
}
