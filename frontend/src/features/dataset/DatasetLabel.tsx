import { Link } from 'react-router'
import type { BatchSummary } from '@/api/batches'
import { formatTime } from '@/lib/format'

/** Says which data every figure on the page comes from. */
export function DatasetLabel({ batch }: { batch: BatchSummary }) {
  return (
    <p className="mb-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-muted">
      <strong
        className={`rounded border px-2 py-0.5 font-medium ${batch.is_shared ? 'border-line text-ink' : 'border-warn text-warn'}`}
      >
        {batch.is_shared ? 'SAR dataset' : 'Your upload'}
      </strong>
      <span className="break-all">{batch.file_name}</span>
      <span>
        {batch.processed_at ? `Processed ${formatTime(batch.processed_at)}` : `Uploaded ${formatTime(batch.created_at)}`}
      </span>
      {!batch.is_shared && (
        <Link to={{ search: '' }} className="text-accent underline">
          Back to the SAR dataset
        </Link>
      )}
    </p>
  )
}
