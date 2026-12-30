import { ChevronDown, ChevronRight } from 'lucide-react'
import { Fragment, useState, type ReactNode } from 'react'
import type { FilterName, Group, Money, Ranking } from '@/api/dashboard'
import { Table, Td, Th } from '@/components/table'
import { Card } from '@/components/ui'
import { formatCount, formatPercent, formatPoints, formatRupees } from '@/lib/format'
import { FILTER_LABEL, valueLabel } from './selection'

type SortKey = 'revenue_paise' | 'gp_paise' | 'gp_pct'
const COLUMNS: { key: SortKey; label: string }[] = [
  { key: 'revenue_paise', label: 'Revenue' },
  { key: 'gp_paise', label: 'GP' },
  { key: 'gp_pct', label: 'GP %' },
]

export type OpenJobs = (name: FilterName, value: string) => void

interface RankTableProps {
  title: string
  name: FilterName
  ranking: Ranking
  overall: Money
  note?: string
  onOpen: OpenJobs
}

/** Highest first by the chosen column. Names link to the jobs behind the row. */
export function RankTable({ title, name, ranking, overall, note, onOpen }: RankTableProps) {
  const [sort, setSort] = useState<SortKey>('revenue_paise')
  const [open, setOpen] = useState<string[]>([])
  const share = sort === 'gp_paise' ? 'gp_share_pct' : 'revenue_share_pct'
  const rows = ranking.rows.toSorted((a, b) => (b[sort] ?? -Infinity) - (a[sort] ?? -Infinity))
  const widest = Math.max(...rows.map((row) => row[share] ?? 0), 1)

  if (ranking.status === 'unavailable')
    return (
      <Card className="min-w-0">
        <h2 className="font-semibold">{title}</h2>
        <p className="mt-2 font-medium">Unavailable</p>
        <p className="text-muted">
          The file has no {ranking.missing_fields.map((field) => field.label.toLowerCase()).join(' or ')} column.
        </p>
      </Card>
    )

  const figures = (row: Group) => (
    <>
      <Td numeric>{formatCount(row.jobs)}</Td>
      <Td numeric>{formatRupees(row.revenue_paise)}</Td>
      <Td numeric>{formatRupees(row.gp_paise)}</Td>
      <Td numeric>{formatPercent(row.gp_pct)}</Td>
      <Td numeric className="text-muted">
        {formatPoints(row.gp_pct_vs_overall)}
      </Td>
      <Td className="min-w-32">
        <span className="flex h-5 items-center gap-2 text-xs tabular-nums">
          <span className="w-10 text-right">{row[share] === null ? '' : `${row[share].toFixed(1)}%`}</span>
          <span className="h-2 flex-1">
            <span
              className="block h-full rounded-r bg-chart"
              style={{ width: `${(Math.max(row[share] ?? 0, 0) / widest) * 100}%` }}
            />
          </span>
        </span>
      </Td>
    </>
  )
  const jobsButton = (filter: FilterName, value: string) => (
    <button
      type="button"
      className="text-left underline decoration-dotted underline-offset-4 hover:decoration-solid"
      onClick={() => onOpen(filter, value)}
    >
      {valueLabel(filter, value)}
    </button>
  )
  const extraRow = (label: ReactNode, money: ReactNode) => (
    <tr className="bg-subtle">
      <Td />
      <Td className="whitespace-nowrap">{label}</Td>
      {money}
    </tr>
  )

  return (
    <Card className="min-w-0 py-3">
      <h2 className="mb-2 font-semibold">
        {title} {note && <span className="font-normal text-muted">{note}</span>}
      </h2>
      <Table label={title}>
        <thead>
          <tr>
            <Th numeric>#</Th>
            <Th>{FILTER_LABEL[name]}</Th>
            <Th numeric>Jobs</Th>
            {COLUMNS.map(({ key, label }) => (
              <Th key={key} numeric aria-sort={sort === key ? 'descending' : undefined}>
                <button
                  type="button"
                  className="font-medium underline decoration-dotted underline-offset-4"
                  onClick={() => setSort(key)}
                >
                  {label} {sort === key && '↓'}
                </button>
              </Th>
            ))}
            <Th numeric>vs overall</Th>
            <Th>% of {sort === 'gp_paise' ? 'GP' : 'revenue'}</Th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => {
            const isOpen = open.includes(row.key)
            const text = valueLabel(name, row.key)
            return (
              <Fragment key={row.key}>
                <tr>
                  <Td numeric className="text-muted">
                    {index + 1}
                  </Td>
                  <Td className="whitespace-nowrap">
                    {jobsButton(name, row.key)}
                    {!!row.codes?.length && (
                      <button
                        type="button"
                        aria-expanded={isOpen}
                        aria-label={`Zone codes in ${text}`}
                        className="ml-1 rounded p-0.5 align-middle text-muted hover:bg-subtle"
                        onClick={() => setOpen(isOpen ? open.filter((key) => key !== row.key) : [...open, row.key])}
                      >
                        {isOpen ? <ChevronDown size={16} aria-hidden /> : <ChevronRight size={16} aria-hidden />}
                      </button>
                    )}
                  </Td>
                  {figures(row)}
                </tr>
                {isOpen &&
                  row.codes!.map((code) => (
                    <tr key={code.key} className="text-muted">
                      <Td />
                      <Td className="pl-7 whitespace-nowrap">{jobsButton('zone_code', code.key)}</Td>
                      {figures(code)}
                    </tr>
                  ))}
              </Fragment>
            )
          })}
          {ranking.blank &&
            extraRow(
              <>
                {jobsButton(name, ranking.blank.key)} <span className="text-xs text-muted">Not ranked</span>
              </>,
              figures(ranking.blank),
            )}
          {extraRow(
            <strong className="font-semibold">Overall</strong>,
            <>
              <Td numeric>{formatCount(overall.jobs)}</Td>
              <Td numeric>{formatRupees(overall.revenue_paise)}</Td>
              <Td numeric>{formatRupees(overall.gp_paise)}</Td>
              <Td numeric>{formatPercent(overall.gp_pct)}</Td>
              <Td />
              <Td />
            </>,
          )}
        </tbody>
      </Table>
    </Card>
  )
}
