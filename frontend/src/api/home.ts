import { queryOptions } from '@tanstack/react-query'
import type { BatchSummary } from './batches'
import { api } from './client'
import type { ExceptionCheck, Kpis, Ranking } from './dashboard'
import type { CrmCounts, Enquiry } from './enquiries'

export type Priority = 'high' | 'medium' | 'low'

export interface AttentionItem {
  priority: Priority
  kind:
    | 'overdue'
    | 'held'
    | 'negative_margin'
    | 'due_today'
    | 'no_salesperson'
    | 'no_customer'
    | 'question'
    | 'corrections'
  count: number
  rule_code: string | null
  question: string | null
}

export interface Attention {
  checked_at: string
  items: AttentionItem[]
  cannot_check: ExceptionCheck[]
}

export interface CrmSnapshot {
  counts: CrmCounts
  /** Open enquiries, the oldest follow-up first. */
  urgent: (Enquiry & { days_overdue: number })[]
}

/** Each part of Home reports for itself, so one that fails doesn't take the others with it. */
export type Section<T> = { status: 'ready'; data: T } | { status: 'empty' | 'error'; data: null }

export interface Home {
  dataset: Section<BatchSummary>
  kpis: Section<{ kpis: Kpis; rows_received: number; quality_score_pct: number | null }>
  attention: Section<Attention>
  crm: Section<CrmSnapshot>
  overview: Section<{ by_month: Ranking; by_zone: Ranking }>
  activity: Section<BatchSummary[]>
}

export const homeQuery = queryOptions({ queryKey: ['home'], queryFn: () => api<Home>('/home') })
