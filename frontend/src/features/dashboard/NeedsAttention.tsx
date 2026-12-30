import { CircleCheck, CircleHelp, TriangleAlert } from 'lucide-react'
import type { Dashboard, ExceptionKey } from '@/api/dashboard'
import { Card } from '@/components/ui'
import { formatCount, formatDate, plural } from '@/lib/format'
import { EXCEPTION_LABEL } from './selection'

/** A check that found nothing is different from one that can't run, so the two are listed apart. */
export function NeedsAttention({ data, onOpen }: { data: Dashboard; onOpen: (key: ExceptionKey) => void }) {
  const checked = data.exceptions.filter((item) => item.status === 'checked')
  const cannot = data.exceptions.filter((item) => item.status === 'unavailable')
  return (
    <Card className="py-3">
      <h2 className="font-semibold">Needs attention</h2>
      <h3 className="mt-2 text-xs font-medium text-muted">Checked</h3>
      <ul aria-label="Checked" className="divide-y divide-line">
        {checked.map(({ key, count, unclear }) => (
          <li key={key} className="flex items-center gap-2 py-1.5">
            {count ? (
              <TriangleAlert size={16} aria-hidden className="shrink-0 text-warn" />
            ) : (
              <CircleCheck size={16} aria-hidden className="shrink-0 text-good" />
            )}
            <span className="flex-1">
              {count ? (
                <button
                  type="button"
                  className="text-left underline decoration-dotted underline-offset-4 hover:decoration-solid"
                  onClick={() => onOpen(key)}
                >
                  {EXCEPTION_LABEL[key]}
                </button>
              ) : (
                EXCEPTION_LABEL[key]
              )}
              {!!unclear && (
                <span className="block text-xs text-muted">
                  Not judged: {plural(unclear, 'job')} with a date that can't be read
                </span>
              )}
            </span>
            <span className="font-semibold tabular-nums">{formatCount(count!)}</span>
          </li>
        ))}
      </ul>
      {cannot.length > 0 && (
        <>
          <h3 className="mt-2 text-xs font-medium text-muted">Cannot be checked</h3>
          <ul aria-label="Cannot be checked" className="divide-y divide-line">
            {cannot.map(({ key, missing_fields }) => (
              <li key={key} className="flex items-start gap-2 py-1.5">
                <CircleHelp size={16} aria-hidden className="mt-0.5 shrink-0 text-muted" />
                <span>
                  {EXCEPTION_LABEL[key]}
                  <span className="block text-xs text-muted">
                    No {missing_fields.map((field) => field.label.toLowerCase()).join(' or ')} column
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
      {data.as_of && (
        <p className="mt-1 border-t border-line pt-2 text-xs text-muted">
          Latest date in the file: {formatDate(data.as_of)}.
          {checked.some((item) => item.key === 'unpaid_over_60_days') && ' Unpaid days are counted to this date.'}
        </p>
      )}
    </Card>
  )
}
