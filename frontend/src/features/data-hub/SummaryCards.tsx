import { Link, useSearchParams } from 'react-router'
import type { BatchSummary } from '@/api/batches'
import { withParams } from '@/features/dataset/useDataset'
import { formatCount } from '@/lib/format'

export function SummaryCards({ batch }: { batch: BatchSummary }) {
  const [params] = useSearchParams()
  const show = (status: string) => withParams(params, { tab: 'records', row_status: status, rule: null, page: null })
  const cards = [
    { label: 'Rows received', value: batch.rows_received },
    { label: 'Usable jobs', value: batch.rows_accepted, to: show('accepted') },
    { label: 'Excluded', value: batch.rows_excluded, to: show('excluded') },
    { label: 'On hold', value: batch.rows_held, to: show('held') },
  ]
  return (
    <dl className="mb-5 grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
      {cards.map(({ label, value, to }) => (
        <div key={label} className="rounded-lg border border-line bg-card p-3">
          <dt className="text-muted">{label}</dt>
          <dd className="mt-1 text-2xl font-semibold tabular-nums">
            {value === null ? (
              <span className="text-base">Unavailable</span>
            ) : to ? (
              <Link to={to} className="underline decoration-line underline-offset-4 hover:decoration-accent">
                {formatCount(value)}
              </Link>
            ) : (
              formatCount(value)
            )}
          </dd>
        </div>
      ))}
      <div className="rounded-lg border border-line bg-card p-3">
        <dt className="text-muted">Quality score</dt>
        <dd className="mt-1">
          <span className="text-2xl font-semibold tabular-nums">
            {batch.quality_score_pct === null ? 'Unavailable' : `${batch.quality_score_pct.toFixed(1)}%`}
          </span>
          {batch.rows_arrived_clean !== null && (
            <span className="block text-xs text-muted">{formatCount(batch.rows_arrived_clean)} rows arrived clean</span>
          )}
        </dd>
      </div>
      <div className="rounded-lg border border-line bg-card p-3">
        <dt className="text-muted">Status</dt>
        <dd className="mt-1 text-lg font-semibold">{batch.status === 'completed' ? 'Processed' : 'Failed'}</dd>
      </div>
    </dl>
  )
}
