import type { ReviewResult, ReviewRow } from '@/api/reviews'

export const REVIEW_STATUS: Record<ReviewRow['status'], string> = {
  open: 'Open',
  completed: 'Completed',
  cancelled: 'Cancelled',
}

export const RESULT: Record<ReviewResult, string> = {
  kept: 'Kept',
  removed: 'Removed',
  already_gone: 'Already gone',
  blocked: 'Blocked',
}

export const scopeText = ({ scope, scope_name }: ReviewRow) =>
  scope === 'everyone' ? 'Everyone' : `The ${scope_name} ${scope}`
