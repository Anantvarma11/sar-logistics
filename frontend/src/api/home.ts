import { queryOptions } from '@tanstack/react-query'
import type { BatchSummary } from './batches'
import { api } from './client'
import type { ExceptionCheck, Kpis } from './dashboard'
import type { CrmCounts } from './enquiries'

export interface Home {
  /** Null until the shared dataset is loaded. */
  dataset: { batch: BatchSummary; corrections: number; kpis: Kpis; exceptions: ExceptionCheck[] } | null
  crm: CrmCounts
}

export const homeQuery = queryOptions({ queryKey: ['home'], queryFn: () => api<Home>('/home') })
