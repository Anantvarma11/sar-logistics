import { queryOptions } from '@tanstack/react-query'
import { api } from './client'

export type ReviewScope = 'everyone' | 'role' | 'project'
export type ReviewResult = 'kept' | 'removed' | 'already_gone' | 'blocked'

export interface ReviewRow {
  id: string
  name: string
  scope: ReviewScope
  scope_name: string | null
  due_date: string | null
  status: 'open' | 'completed' | 'cancelled'
  created_by: string
  created_at: string
  completed_at: string | null
  items: number
  decided: number
}

export interface ReviewList {
  reviews: ReviewRow[]
  roles: { id: string; name: string }[]
  projects: { id: string; name: string }[]
}

export interface ReviewLine {
  id: string
  user_name: string
  username: string
  is_sample: boolean
  is_shared: boolean
  /** About the signed-in user, who can't decide it. */
  is_mine: boolean
  /** As it was when the review was made. */
  last_sign_in_at: string | null
  kind: 'role' | 'project'
  target_name: string
  through_teams: string | null
  decision: 'keep' | 'remove' | null
  note: string | null
  decided_by: string | null
  decided_at: string | null
  result: ReviewResult | null
  result_reason: string | null
}

export interface ReviewDetail extends ReviewRow {
  lines: ReviewLine[]
  can_change: boolean
  can_complete: boolean
}

export interface Outcome {
  item_id: string
  user_name: string
  target_name: string
  kind: 'role' | 'project'
  /** Null when nobody reviewed it. */
  result: ReviewResult | null
  reason: string | null
}

const URL = '/access/reviews'

export const reviewsQuery = queryOptions({ queryKey: ['access', 'reviews'], queryFn: () => api<ReviewList>(URL) })
export const reviewQuery = (id: string) =>
  queryOptions({ queryKey: ['access', 'reviews', id], queryFn: () => api<ReviewDetail>(`${URL}/${id}`) })

export const addReview = (json: { name: string; scope: string; target_id: string; due_date: string }) =>
  api<ReviewDetail>(URL, { method: 'POST', json })
export const decideLine = (id: string, lineId: string, json: { decision: 'keep' | 'remove'; note?: string }) =>
  api<ReviewDetail>(`${URL}/${id}/items/${lineId}`, { method: 'PUT', json })
export const cancelReview = (id: string) => api<void>(`${URL}/${id}/cancel`, { method: 'POST' })

/** What completing would do now. Nothing is saved. */
export const previewReview = (id: string) => api<Outcome[]>(`${URL}/${id}/preview`, { method: 'POST' })
export const completeReview = (id: string, removals: string[]) =>
  api<ReviewDetail>(`${URL}/${id}/complete`, { method: 'POST', json: { removals } })
export const reportAddress = (id: string) => `/api${URL}/${id}/report.csv`
