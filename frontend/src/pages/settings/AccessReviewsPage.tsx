import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router'
import { useCan } from '@/api/auth'
import { reviewsQuery } from '@/api/reviews'
import { QueryView } from '@/components/QueryView'
import { Button } from '@/components/ui'
import { NewReviewDrawer } from '@/features/reviews/NewReviewDrawer'
import { ReviewPanel } from '@/features/reviews/ReviewPanel'
import { ReviewTable } from '@/features/reviews/ReviewTable'
import { SettingsFrame } from '@/layout/SettingsFrame'

export function AccessReviewsPage() {
  const can = useCan()
  // The open review is in the address, so a refresh keeps it.
  const [params, setParams] = useSearchParams()
  const openId = params.get('review')
  return (
    <SettingsFrame
      title="Access Reviews"
      purpose="A check of who has which roles and projects. Nothing changes until a review is completed."
      needs={can('reviews.manage') ? undefined : { permission: 'access.view', to: 'see access reviews' }}
      manage="reviews.manage"
      action={
        !openId && (
          <Button variant="primary" onClick={() => setParams({ new: '1' })}>
            New review
          </Button>
        )
      }
    >
      {openId ? <ReviewPanel key={openId} id={openId} /> : <Reviews />}
      {params.has('new') && (
        <NewReviewDrawer
          onClose={() => setParams({}, { replace: true })}
          onMade={(review) => setParams({ review: review.id }, { replace: true })}
        />
      )}
    </SettingsFrame>
  )
}

function Reviews() {
  const query = useQuery(reviewsQuery)
  return <QueryView query={query}>{({ reviews }) => <ReviewTable reviews={reviews} />}</QueryView>
}
