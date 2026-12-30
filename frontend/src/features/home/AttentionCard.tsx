import { Link } from 'react-router'
import type { Attention, AttentionItem, Home, Priority } from '@/api/home'
import { EXCEPTION_LABEL } from '@/features/dashboard/selection'
import { RuleTag } from '@/features/data-hub/labels'
import { formatCount, formatTime } from '@/lib/format'
import { HomeCard } from './HomeCard'

const PRIORITIES: { key: Priority; label: string; look: string }[] = [
  { key: 'high', label: 'High', look: 'border-bad text-bad' },
  { key: 'medium', label: 'Medium', look: 'border-warn text-warn' },
  { key: 'low', label: 'Low', look: 'border-line text-muted' },
]

/** Each address opens a page that is already filtered to exactly the records counted here. */
const LINE: Record<Exclude<AttentionItem['kind'], 'question'>, { label: string; to: string }> = {
  overdue: { label: 'Overdue follow-ups', to: '/crm?view=overdue' },
  held: { label: 'Jobs on hold, left out of the totals', to: '/data-hub?tab=records&row_status=held' },
  negative_margin: { label: 'Jobs with a negative margin', to: '/dashboard?jobs=negative_margin' },
  due_today: { label: 'Follow-ups due today', to: '/crm?view=today' },
  requests: { label: 'Access requests waiting for you', to: '/settings/access/requests' },
  no_salesperson: { label: 'Jobs with no salesperson', to: '/dashboard?jobs=no_salesperson' },
  no_customer: { label: 'Jobs with no customer', to: '/dashboard?jobs=no_customer' },
  corrections: { label: 'Corrections to send to branches', to: '/data-hub?tab=corrections' },
}

export function AttentionCard({ section, onRetry }: { section: NonNullable<Home['attention']>; onRetry: () => void }) {
  return (
    <HomeCard title="Needs attention" section={section} onRetry={onRetry}>
      {(attention) => <Lines attention={attention} />}
    </HomeCard>
  )
}

function Lines({ attention: { items, cannot_check, checked_at } }: { attention: Attention }) {
  return (
    <>
      {items.length === 0 ? (
        <p>
          Nothing needs attention. <span className="text-muted">Checked {formatTime(checked_at)}.</span>
        </p>
      ) : (
        <div className="divide-y divide-line">
          {PRIORITIES.map(({ key, label, look }) => {
            const lines = items.filter((item) => item.priority === key)
            if (lines.length === 0) return null
            return (
              <section key={key} aria-label={`${label} priority`} className="gap-3 py-1.5 sm:flex">
                <h3 className="w-16 shrink-0 pt-1">
                  <span className={`rounded border px-1.5 text-xs font-medium ${look}`}>{label}</span>
                </h3>
                <ul className="min-w-0 flex-1">
                  {lines.map((item) => (
                    <li key={item.kind + item.rule_code}>
                      <Line item={item} />
                    </li>
                  ))}
                </ul>
              </section>
            )
          })}
        </div>
      )}
      {cannot_check.length > 0 && (
        <p className="border-t border-line pt-2 text-xs text-muted">
          Can't be checked:{' '}
          {cannot_check
            .map(
              ({ key, missing_fields }) =>
                `${EXCEPTION_LABEL[key].toLowerCase()} (no ${missing_fields.map((f) => f.label.toLowerCase()).join(' or ')} column)`,
            )
            .join(', ')}
          .
        </p>
      )}
      <details className="mt-1.5 text-xs text-muted">
        <summary>How priority is set</summary>
        <p className="mt-1">
          The rules are fixed. High: a customer is waiting past the agreed date, or money is missing or being lost.
          Medium: due today, or a fact that SAR has to supply. Low: corrections for branches that don't stop the review.
          One job can be in more than one line, so the lines are never added up.
        </p>
      </details>
    </>
  )
}

function Line({ item }: { item: AttentionItem }) {
  const { label, to } =
    item.kind === 'question'
      ? { label: item.question!, to: `/data-hub?tab=issues&rule=${item.rule_code}` }
      : LINE[item.kind]
  return (
    <Link to={to} className="-mx-1.5 flex items-baseline justify-between gap-4 rounded px-1.5 py-1 hover:bg-subtle">
      <span className="underline decoration-dotted underline-offset-4">
        {item.rule_code && <RuleTag code={item.rule_code} />} {label}
      </span>
      <span className="font-semibold tabular-nums">{formatCount(item.count)}</span>
    </Link>
  )
}
