import { Link } from 'react-router'
import type { ReviewRow } from '@/api/reviews'
import { Table, Td, Th } from '@/components/table'
import { EmptyState, Tag } from '@/components/ui'
import { formatDate, formatTime } from '@/lib/format'
import { REVIEW_STATUS, scopeText } from './labels'

export function ReviewTable({ reviews }: { reviews: ReviewRow[] }) {
  if (reviews.length === 0)
    return (
      <EmptyState title="No reviews yet">A review lists who has access now, so that someone can check it.</EmptyState>
    )
  return (
    <Table label="Access reviews">
      <thead>
        <tr>
          <Th>Review</Th>
          <Th>Covers</Th>
          <Th>Status</Th>
          <Th numeric>Decided</Th>
          <Th>Due</Th>
          <Th>Started</Th>
        </tr>
      </thead>
      <tbody>
        {reviews.map((review) => (
          <tr key={review.id}>
            <Td className="min-w-40">
              <Link to={`?review=${review.id}`} className="font-medium break-words text-accent underline">
                {review.name}
              </Link>
            </Td>
            <Td>{scopeText(review)}</Td>
            <Td>
              <Tag look={review.status === 'open' ? 'border-accent text-accent' : undefined}>
                {REVIEW_STATUS[review.status]}
              </Tag>
            </Td>
            <Td numeric>
              {review.decided} of {review.items}
            </Td>
            <Td className="whitespace-nowrap">{review.due_date ? formatDate(review.due_date) : 'Not set'}</Td>
            <Td>
              {formatTime(review.created_at)} <span className="text-muted">by {review.created_by}</span>
            </Td>
          </tr>
        ))}
      </tbody>
    </Table>
  )
}
