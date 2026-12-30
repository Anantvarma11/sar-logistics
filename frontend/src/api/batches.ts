import { queryOptions } from '@tanstack/react-query'
import { api } from './client'

export interface NamedField {
  name: string
  label: string
}

export type DateBasis = 'shipment_date' | 'booking_date'
export type RowStatus = 'accepted' | 'excluded' | 'held'
export type Action = 'fixed' | 'excluded' | 'flagged' | 'held'

export interface BatchSummary {
  id: string
  file_name: string
  sheet_name: string | null
  is_shared: boolean
  status: 'processing' | 'completed' | 'failed'
  error_message: string | null
  date_basis: DateBasis
  created_at: string
  processed_at: string | null
  rows_received: number | null
  rows_accepted: number | null
  rows_excluded: number | null
  rows_held: number | null
  rows_arrived_clean: number | null
  quality_score_pct: number | null
  currency_source: 'column' | 'headings' | 'confirmed'
  unavailable_fields: NamedField[]
  /** In the file, but only as part of another column. */
  combined_fields: (NamedField & { column: string })[]
  unmapped_columns: string[]
}

interface Totals {
  revenue_paise: number
  gp_paise: number
}

export interface Bridge {
  has_supplied_gp: boolean
  before: Totals
  after: Totals
  change: Totals
  steps: (Totals & { key: string; rows: number })[]
}

export interface IssueExample {
  row_number: number | null
  job_no: string | null
  field: string | null
  raw_value: string | null
  clean_value: string | null
  action: Action
  reason: string
}

export interface IssueGroup {
  rule_code: string
  title: string
  why: string
  count: number
  actions: Partial<Record<Action, number>>
  about_whole_file: boolean
  needs_source_fix: boolean
  lowers_score: boolean
  examples: IssueExample[]
}

export interface QualityReport {
  batch: BatchSummary
  bridge: Bridge
  issues: IssueGroup[]
  other_rules: {
    rule_code: string
    title: string
    status: 'none_found' | 'unavailable'
    missing_fields: NamedField[]
  }[]
  open_questions: { rule_code: string | null; question: string; count: number | null }[]
}

export interface RecordCell {
  value: string | number | boolean | null
  kind: 'text' | 'number' | 'date' | 'money' | 'bool' | 'blank' | 'error'
  rules: string[]
}

export interface RecordRow {
  row_number: number
  row_status: RowStatus
  currency: string | null
  cells: Record<string, RecordCell>
  issues: { rule_code: string; title: string; action: Action; reason: string }[]
}

export interface RecordPage {
  view: 'raw' | 'clean'
  page: number
  page_size: number
  total_rows: number
  columns: { key: string; label: string }[]
  rows: RecordRow[]
}

export interface CorrectionList {
  count: number
  has_branch: boolean
  groups: {
    zone_code: string
    zone: string | null
    count: number
    items: {
      rule_code: string
      issue: string
      job_no: string | null
      row_number: number | null
      branch: string | null
      field: string | null
      raw_value: string | null
      suggested_value: string | null
      what_to_do: string
      details: string
    }[]
  }[]
}

export interface Preview {
  file_name: string
  sheets: string[]
  sheet: string | null
  headings: string[]
  rows_found: number
  sample_rows: { row_number: number; values: (string | null)[] }[]
  fields: (NamedField & { required: boolean })[]
  suggested_mapping: Record<string, string>
  suggested_date_basis: DateBasis | null
  currency_is_named: boolean
  uses_last_confirmed_mapping: boolean
}

export const batchesQuery = queryOptions({
  queryKey: ['batches'],
  queryFn: () => api<{ batches: BatchSummary[] }>('/batches'),
})

export const batchQuery = (id: string) =>
  queryOptions({ queryKey: ['batches', id], queryFn: () => api<BatchSummary>(`/batches/${encodeURIComponent(id)}`) })

export const qualityQuery = (id: string) =>
  queryOptions({ queryKey: ['batches', id, 'quality'], queryFn: () => api<QualityReport>(`/batches/${id}/quality`) })

export const correctionsQuery = (id: string) =>
  queryOptions({
    queryKey: ['batches', id, 'corrections'],
    queryFn: () => api<CorrectionList>(`/batches/${id}/corrections`),
  })

export const recordsQuery = (id: string, options: Record<string, string>) => {
  const search = new URLSearchParams(options).toString()
  return queryOptions({
    queryKey: ['batches', id, 'records', search],
    queryFn: () => api<RecordPage>(`/batches/${id}/records?${search}`),
  })
}

export function previewFile(input: { file: File; sheet?: string }): Promise<Preview> {
  const form = new FormData()
  form.set('file', input.file)
  if (input.sheet) form.set('sheet', input.sheet)
  return api('/batches/preview', { method: 'POST', form })
}

export interface UploadChoices {
  file: File
  sheet: string | null
  mapping: Record<string, string>
  dateBasis: DateBasis | null
  amountsAreInr: boolean
}

export function processFile(choices: UploadChoices): Promise<{ batch: BatchSummary; reused: boolean }> {
  const form = new FormData()
  form.set('file', choices.file)
  form.set('mapping', JSON.stringify(choices.mapping))
  if (choices.sheet) form.set('sheet', choices.sheet)
  if (choices.dateBasis) form.set('date_basis', choices.dateBasis)
  form.set('amounts_are_inr', String(choices.amountsAreInr))
  return api('/batches', { method: 'POST', form })
}
