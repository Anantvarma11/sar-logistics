import { lazy, Suspense } from 'react'
import type { Ranking } from '@/api/dashboard'
import { Table, Td, Th } from '@/components/table'
import { Card, Loading } from '@/components/ui'
import { formatCount, formatPercent, formatRupees, plural } from '@/lib/format'
import type { OpenJobs } from './RankTable'
import { valueLabel } from './selection'

// The chart library is only downloaded when a chart is shown.
const MonthlyChart = lazy(() => import('./MonthlyChart'))

export function MonthlyCard(props: { months: Ranking; onOpen: OpenJobs }) {
  return (
    <Card className="min-w-0 py-3">
      <h2 className="font-semibold">Revenue and gross profit by month</h2>
      <MonthlyFigures {...props} />
    </Card>
  )
}

interface MonthlyFiguresProps {
  months: Ranking
  /** Without it, the months in the table are plain text. */
  onOpen?: OpenJobs
  compact?: boolean
}

/** The charts, and the same figures as a table for anyone who can't use a chart. */
export function MonthlyFigures({ months, onOpen, compact }: MonthlyFiguresProps) {
  const rows = months.blank ? [...months.rows, months.blank] : months.rows
  return (
    <>
      {months.rows.length > 0 && (
        <Suspense fallback={<Loading label="Loading the chart" />}>
          <MonthlyChart rows={months.rows} compact={compact} />
        </Suspense>
      )}
      {months.blank && (
        <p className="mt-1 text-xs text-muted">
          Not in the chart: {plural(months.blank.jobs, 'job')} without a date, listed in the table.
        </p>
      )}
      <details className="mt-2">
        <summary className="font-medium">Show as a table</summary>
        <div className="mt-2">
          <Table label="Months">
            <thead>
              <tr>
                <Th>Month</Th>
                <Th numeric>Jobs</Th>
                <Th numeric>Revenue</Th>
                <Th numeric>GP</Th>
                <Th numeric>GP %</Th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.key}>
                  <Td className="whitespace-nowrap">
                    {onOpen ? (
                      <button
                        type="button"
                        className="underline decoration-dotted underline-offset-4 hover:decoration-solid"
                        onClick={() => onOpen('month', row.key)}
                      >
                        {valueLabel('month', row.key)}
                      </button>
                    ) : (
                      valueLabel('month', row.key)
                    )}
                  </Td>
                  <Td numeric>{formatCount(row.jobs)}</Td>
                  <Td numeric>{formatRupees(row.revenue_paise)}</Td>
                  <Td numeric>{formatRupees(row.gp_paise)}</Td>
                  <Td numeric>{formatPercent(row.gp_pct)}</Td>
                </tr>
              ))}
            </tbody>
          </Table>
        </div>
      </details>
    </>
  )
}
