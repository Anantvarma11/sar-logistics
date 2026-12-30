import { keepPreviousData, useQuery } from '@tanstack/react-query'
import type { FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { recordsQuery, type QualityReport, type RecordPage, type RowStatus } from '@/api/batches'
import { QueryView } from '@/components/QueryView'
import { Button, EmptyState } from '@/components/ui'
import { Table, Td, Th } from '@/components/table'
import { withParams } from '@/features/dataset/useDataset'
import { formatCount } from '@/lib/format'
import { cellText, ROW_STATUS, RuleTag, StatusTag } from './labels'

const SORTABLE = new Set(['job_date', 'revenue_paise', 'gp_paise'])
const field = 'h-9 rounded-md border border-field bg-card px-2.5'

export function RecordsTab({ report }: { report: QualityReport }) {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const view = params.get('view') === 'raw' ? 'raw' : 'clean'
  const options: Record<string, string> = { view }
  for (const name of ['rule', 'row_status', 'search', 'sort', 'page']) {
    const value = params.get(name)
    if (value) options[name] = value
  }
  const query = useQuery({ ...recordsQuery(report.batch.id, options), placeholderData: keepPreviousData })

  // Any change except turning the page starts again from the first page.
  const change = (changes: Record<string, string | null>) =>
    void navigate(withParams(params, { page: null, ...changes }), { preventScrollReset: true })

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    change({ search: String(new FormData(event.currentTarget).get('search')).trim() })
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end gap-3">
        <div role="group" aria-label="View" className="inline-flex rounded-md border border-line bg-card p-0.5">
          {(['clean', 'raw'] as const).map((name) => (
            <button
              key={name}
              type="button"
              aria-pressed={view === name}
              onClick={() => change({ view: name === 'raw' ? 'raw' : null, sort: null })}
              className="rounded px-3 py-1.5 text-muted aria-pressed:bg-subtle aria-pressed:font-medium aria-pressed:text-ink"
            >
              {name === 'clean' ? 'After cleaning' : 'As in the file'}
            </button>
          ))}
        </div>
        <label>
          <span className="mb-1 block text-xs text-muted">Issue</span>
          <select className={field} value={params.get('rule') ?? ''} onChange={(e) => change({ rule: e.target.value })}>
            <option value="">All rows</option>
            {report.issues
              .filter((group) => !group.about_whole_file)
              .map((group) => (
                <option key={group.rule_code} value={group.rule_code}>
                  {group.rule_code} {group.title} ({group.count})
                </option>
              ))}
          </select>
        </label>
        <label>
          <span className="mb-1 block text-xs text-muted">Row status</span>
          <select
            className={field}
            value={params.get('row_status') ?? ''}
            onChange={(e) => change({ row_status: e.target.value })}
          >
            <option value="">All</option>
            {(Object.keys(ROW_STATUS) as RowStatus[]).map((status) => (
              <option key={status} value={status}>
                {ROW_STATUS[status]}
              </option>
            ))}
          </select>
        </label>
        <form onSubmit={search} className="flex items-end gap-2">
          <label>
            <span className="mb-1 block text-xs text-muted">Job, customer or salesperson</span>
            <input
              key={params.get('search')}
              name="search"
              type="search"
              maxLength={100}
              defaultValue={params.get('search') ?? ''}
              className={field}
            />
          </label>
          <Button type="submit">Search</Button>
        </form>
      </div>
      <QueryView query={query}>
        {(page) =>
          page.total_rows === 0 ? (
            <EmptyState title="No rows match">
              <Button onClick={() => change({ rule: null, row_status: null, search: null })}>Show all rows</Button>
            </EmptyState>
          ) : (
            <>
              <RecordTable page={page} sort={params.get('sort')} onSort={(sort) => change({ sort })} />
              <Pages page={page} onChange={(number) => change({ page: String(number) })} />
            </>
          )
        }
      </QueryView>
    </div>
  )
}

interface RecordTableProps {
  page: RecordPage
  sort: string | null
  onSort: (sort: string | null) => void
}

function RecordTable({ page, sort, onSort }: RecordTableProps) {
  return (
    <Table label="Records">
      <thead>
        <tr>
          <Th numeric>Row</Th>
          <Th>Status</Th>
          {page.columns.map(({ key, label }) => {
            const sortable = page.view === 'clean' && SORTABLE.has(key)
            const direction = sort === key ? 'ascending' : sort === `-${key}` ? 'descending' : undefined
            return (
              <Th key={key} numeric={key.endsWith('_paise')} aria-sort={direction}>
                {sortable ? (
                  <button
                    type="button"
                    className="font-medium underline decoration-dotted underline-offset-4"
                    onClick={() => onSort(direction === 'descending' ? key : direction ? null : `-${key}`)}
                  >
                    {label} {direction && (direction === 'ascending' ? '↑' : '↓')}
                  </button>
                ) : (
                  label
                )}
              </Th>
            )
          })}
        </tr>
      </thead>
      <tbody>
        {page.rows.map((row) => {
          const titles = Object.fromEntries(row.issues.map((issue) => [issue.rule_code, issue.title]))
          return (
            <tr key={row.row_number}>
              <Td numeric>{row.row_number}</Td>
              <Td>
                <StatusTag status={row.row_status} />
              </Td>
              {page.columns.map(({ key }) => {
                const cell = row.cells[key]!
                return (
                  <Td
                    key={key}
                    numeric={cell.kind === 'money' || (page.view === 'raw' && cell.kind === 'number')}
                    className={`whitespace-nowrap ${cell.rules.length ? 'bg-subtle' : ''}`}
                  >
                    <span className={cell.value === null ? 'text-muted italic' : ''}>
                      {cellText(key, cell, row.currency)}
                    </span>
                    {cell.rules.length > 0 && (
                      <span className="ml-1 inline-flex gap-1">
                        {cell.rules.map((code) => (
                          <RuleTag key={code} code={code} title={titles[code]} />
                        ))}
                      </span>
                    )}
                  </Td>
                )
              })}
            </tr>
          )
        })}
      </tbody>
    </Table>
  )
}

function Pages({ page, onChange }: { page: RecordPage; onChange: (page: number) => void }) {
  const first = (page.page - 1) * page.page_size + 1
  const last = Math.min(page.page * page.page_size, page.total_rows)
  return (
    <nav aria-label="Pages" className="flex items-center justify-between">
      <p className="text-muted">
        Rows {formatCount(first)} to {formatCount(last)} of {formatCount(page.total_rows)}
      </p>
      <div className="flex gap-2">
        <Button disabled={page.page === 1} onClick={() => onChange(page.page - 1)}>
          Previous
        </Button>
        <Button disabled={last >= page.total_rows} onClick={() => onChange(page.page + 1)}>
          Next
        </Button>
      </div>
    </nav>
  )
}
