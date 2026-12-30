import { keepPreviousData, queryOptions } from '@tanstack/react-query'
import type { BatchSummary, NamedField } from './batches'
import { api } from './client'

/** The filters both endpoints accept, in the order the filter bar shows them. */
export const FILTERS = [
  'month',
  'zone',
  'zone_code',
  'salesperson',
  'shipment_type',
  'branch',
  'mode',
  'direction',
  'trade_lane',
] as const
export type FilterName = (typeof FILTERS)[number]
export type Selection = Partial<Record<FilterName, string[]>>

export interface Money {
  jobs: number
  revenue_paise: number
  cost_paise: number
  gp_paise: number
  gp_pct: number | null
  jobs_missing_financials: number
}

export interface Group extends Money {
  /** Also the filter value that selects exactly these jobs. */
  key: string
  revenue_share_pct: number | null
  gp_share_pct: number | null
  gp_pct_vs_overall: number | null
  /** Only zones have these. */
  codes?: Group[]
}

export interface Ranking {
  status: 'available' | 'unavailable'
  missing_fields: NamedField[]
  rows: Group[]
  /** Jobs without a value, such as no salesperson. */
  blank: Group | null
}

export type ExceptionKey =
  | 'negative_margin'
  | 'unpaid_over_60_days'
  | 'delivered_no_invoice'
  | 'no_salesperson'
  | 'no_customer'
  | 'missing_financials'

export interface ExceptionCheck {
  key: ExceptionKey
  status: 'checked' | 'unavailable'
  count: number | null
  /** Jobs with a date that is there but can't be read. */
  unclear: number | null
  missing_fields: NamedField[]
}

export interface Kpis extends Money {
  avg_payment_days: {
    status: 'available' | 'unavailable'
    value: number | null
    paid_jobs: number | null
    missing_fields: NamedField[]
  }
  change_from_previous_month: {
    month: string
    jobs: number
    revenue_paise: number
    gp_paise: number
    gp_pct: number | null
  } | null
}

export interface Dashboard {
  batch: BatchSummary
  as_of: string | null
  filters: {
    applied: Selection
    options: Selection
    unavailable: { field: FilterName; reason: string }[]
  }
  kpis: Kpis
  by_zone: Ranking
  by_branch: Ranking
  by_salesperson: Ranking
  by_trade_lane: Ranking
  by_month: Ranking
  exceptions: ExceptionCheck[]
}

export interface Shipment {
  row_number: number
  job_no: string | null
  job_date: string | null
  zone: string | null
  zone_code: string | null
  branch: string | null
  salesperson: string | null
  customer: string | null
  trade_lane: string | null
  revenue_paise: number | null
  cost_paise: number | null
  gp_paise: number | null
  gp_pct: number | null
  invoice_date: string | null
  payment_date: string | null
  status: string | null
}

export interface ShipmentPage {
  totals: Money
  available_fields: string[]
  page: number
  page_size: number
  rows: Shipment[]
}

function toSearch(batchId: string, selection: Selection, more: Record<string, string> = {}): string {
  const search = new URLSearchParams({ batch_id: batchId, ...more })
  for (const name of FILTERS) for (const value of selection[name] ?? []) search.append(name, value)
  return search.toString()
}

/** The last figures stay on screen, dimmed, while new ones load. */
export const dashboardQuery = (batchId: string, selection: Selection) => {
  const search = toSearch(batchId, selection)
  return queryOptions({
    queryKey: ['dashboard', search],
    queryFn: () => api<Dashboard>(`/dashboard?${search}`),
    placeholderData: keepPreviousData,
  })
}

export const shipmentsQuery = (batchId: string, selection: Selection, more: Record<string, string>) => {
  const search = toSearch(batchId, selection, more)
  return queryOptions({
    queryKey: ['shipments', search],
    queryFn: () => api<ShipmentPage>(`/shipments?${search}`),
    placeholderData: keepPreviousData,
  })
}
