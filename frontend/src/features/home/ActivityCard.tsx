import { Link } from 'react-router'
import type { Home } from '@/api/home'
import { formatCount, formatTime } from '@/lib/format'
import { HomeCard } from './HomeCard'

export function ActivityCard({ section, onRetry }: { section: NonNullable<Home['activity']>; onRetry: () => void }) {
  return (
    <HomeCard
      title="Recent data activity"
      link={{ to: '/data-hub?tab=history', label: 'Open history' }}
      section={section}
      onRetry={onRetry}
    >
      {(batches) =>
        batches.length === 0 ? (
          <p className="text-muted">No file has been processed yet.</p>
        ) : (
          <ul aria-label="Recent files" className="divide-y divide-line">
            {batches.map((batch) => {
              const isReady = batch.status === 'completed'
              return (
                <li key={batch.id} className="py-1.5">
                  <p className="flex justify-between gap-3">
                    {isReady ? (
                      <Link
                        to={`/data-hub?batch=${batch.id}`}
                        className="min-w-0 break-words underline decoration-dotted underline-offset-4"
                      >
                        {batch.file_name}
                      </Link>
                    ) : (
                      <span className="min-w-0 break-words">{batch.file_name}</span>
                    )}
                    <span className={`shrink-0 font-medium ${isReady ? 'text-good' : 'text-bad'}`}>
                      {isReady ? 'Processed' : 'Failed'}
                    </span>
                  </p>
                  <p className="text-xs text-muted">
                    {batch.is_shared ? 'SAR dataset' : 'Your upload'}
                    {batch.rows_received !== null && ` · ${formatCount(batch.rows_received)} rows`} ·{' '}
                    {formatTime(batch.processed_at ?? batch.created_at)}
                  </p>
                </li>
              )
            })}
          </ul>
        )
      }
    </HomeCard>
  )
}
