import type { Action, IssueExample, RecordCell, RowStatus } from '@/api/batches'
import { formatAmount, formatDate } from '@/lib/format'

export const ROW_STATUS: Record<RowStatus, string> = {
  accepted: 'Counted',
  excluded: 'Excluded',
  held: 'On hold',
}

export const ACTION: Record<Action, string> = {
  fixed: 'Fixed',
  excluded: 'Excluded',
  flagged: 'Flagged',
  held: 'On hold',
}

export const STEP: Record<string, { label: string; note: string }> = {
  raw_sum: { label: 'Plain total of the file', note: 'What a spreadsheet adds up. It skips text and blank cells.' },
  text_revenue_parsed: { label: 'Amounts typed as text', note: 'Now read as numbers and counted.' },
  blank_gp_filled: { label: 'Missing gross profit', note: 'Calculated as revenue minus cost.' },
  gp_recalculated: { label: 'Gross profit corrected', note: 'Replaced with revenue minus cost, or left out.' },
  duplicates_removed: { label: 'Duplicate rows', note: 'Extra copies taken out.' },
  held_jobs_removed: { label: 'Jobs on hold', note: 'Left out until a question is answered. The plain total added other currencies as if they were rupees.' },
  cleaned: { label: 'Clean total', note: 'Used everywhere in this app.' },
}

export function RuleTag({ code, title }: { code: string; title?: string }) {
  return (
    <span title={title} className="rounded border border-line bg-subtle px-1.5 py-0.5 text-xs font-medium whitespace-nowrap">
      {code}
    </span>
  )
}

export function StatusTag({ status }: { status: RowStatus }) {
  const colour = { accepted: 'text-good', excluded: 'text-muted', held: 'text-warn' }[status]
  return <span className={`font-medium whitespace-nowrap ${colour}`}>{ROW_STATUS[status]}</span>
}

export function cleanValue(ruleCode: string, example: IssueExample): string {
  if (example.clean_value !== null) return example.clean_value
  if (example.raw_value === null) return 'Still missing'
  return ruleCode === 'R15' && example.action === 'flagged' ? 'Left empty' : 'Not changed'
}

const EMPTY: Record<string, string> = { salesperson: 'Unassigned', customer: 'Unknown customer' }

export function cellText(column: string, cell: RecordCell, currency: string | null): string {
  if (cell.kind === 'error') return '(Excel error)'
  if (cell.value === null) return EMPTY[column] ?? 'Empty'
  if (cell.kind === 'money') return formatAmount(Number(cell.value), currency)
  if (cell.kind === 'date') return formatDate(String(cell.value))
  return String(cell.value)
}
