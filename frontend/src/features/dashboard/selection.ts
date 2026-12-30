import { FILTERS, type ExceptionKey, type FilterName, type Selection } from '@/api/dashboard'
import { formatMonth } from '@/lib/format'

export const FILTER_LABEL: Record<FilterName, string> = {
  month: 'Month',
  zone: 'Zone',
  zone_code: 'Zone code',
  salesperson: 'Salesperson',
  shipment_type: 'Shipment type',
  branch: 'Branch',
  mode: 'Mode',
  direction: 'Direction',
  trade_lane: 'Trade lane',
}

export const EXCEPTION_LABEL: Record<ExceptionKey, string> = {
  negative_margin: 'Negative margin',
  unpaid_over_60_days: 'Unpaid for more than 60 days',
  delivered_no_invoice: 'Delivered with no invoice',
  no_salesperson: 'No salesperson',
  no_customer: 'No customer name',
  missing_financials: 'Revenue or cost missing',
}

/** How a filter value reads on screen. */
export function valueLabel(name: FilterName, value: string): string {
  if (value === '__unassigned__') return 'Unassigned'
  if (value === '__none__') return name === 'month' ? 'No date' : `No ${FILTER_LABEL[name].toLowerCase()}`
  return name === 'month' ? formatMonth(value) : value
}

/** The filters live in the address, so a filtered page can be shared, reloaded and undone with Back. */
export function readSelection(params: URLSearchParams): Selection {
  return Object.fromEntries(
    FILTERS.map((name) => [name, params.getAll(name)] as const).filter(([, values]) => values.length > 0),
  )
}

export function toggleValue(params: URLSearchParams, name: FilterName, value: string): URLSearchParams {
  const next = new URLSearchParams(params)
  const values = params.getAll(name)
  next.delete(name)
  for (const kept of values.includes(value) ? values.filter((v) => v !== value) : [...values, value])
    next.append(name, kept)
  return next
}

/** Removes one filter, or all of them, and keeps the dataset. */
export function clearFilters(params: URLSearchParams, names: readonly FilterName[] = FILTERS): URLSearchParams {
  const next = new URLSearchParams(params)
  for (const name of names) next.delete(name)
  return next
}
