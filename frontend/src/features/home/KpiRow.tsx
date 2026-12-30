import { useId } from 'react'
import { Link } from 'react-router'
import type { Home } from '@/api/home'
import { formatCount, formatPercent, formatRupees, formatShort } from '@/lib/format'
import { SectionError } from './HomeCard'

interface Item {
  label: string
  value: string
  detail: string
  /** The full value, shown on hover and on keyboard focus. */
  exact?: string
  to: string
}

function kpiItems(section: NonNullable<Home['kpis']>): Item[] {
  if (section.status !== 'ready')
    return ['Revenue', 'Gross profit', 'Margin', 'Total shipments', 'Data quality'].map((label) => ({
      label,
      value: 'Unavailable',
      detail: 'No dataset available',
      to: '/data-hub',
    }))
  const { kpis, rows_received, quality_score_pct } = section.data
  return [
    {
      label: 'Revenue',
      value: formatShort(kpis.revenue_paise),
      detail: 'Cleaned jobs only',
      exact: formatRupees(kpis.revenue_paise),
      to: '/dashboard',
    },
    {
      label: 'Gross profit',
      value: formatShort(kpis.gp_paise),
      detail: 'Revenue minus cost',
      exact: formatRupees(kpis.gp_paise),
      to: '/dashboard',
    },
    { label: 'Margin', value: formatPercent(kpis.gp_pct), detail: 'Total GP ÷ total revenue', to: '/dashboard' },
    {
      label: 'Total shipments',
      value: formatCount(kpis.jobs),
      detail: `of ${formatCount(rows_received)} rows received`,
      to: '/data-hub',
    },
    {
      label: 'Data quality',
      value: quality_score_pct === null ? 'Unavailable' : `${quality_score_pct.toFixed(1)}%`,
      detail: 'Rows that arrived clean',
      to: '/data-hub',
    },
  ]
}

export function KpiRow({ section, onRetry }: { section: NonNullable<Home['kpis']>; onRetry: () => void }) {
  if (section.status === 'error')
    return (
      <div className="mb-3 rounded-lg border border-line bg-card p-3">
        <SectionError onRetry={onRetry} />
      </div>
    )
  return (
    <ul aria-label="Key figures" className="mb-3 grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-5">
      {kpiItems(section).map((item) => (
        <Kpi key={item.label} {...item} />
      ))}
    </ul>
  )
}

function Kpi({ label, value, detail, exact, to }: Item) {
  const id = useId()
  return (
    <li className="min-w-0">
      <Link
        to={to}
        aria-describedby={exact && id}
        className="group relative block h-full rounded-lg border border-line bg-card px-3 py-2 hover:border-accent"
      >
        <span className="block text-muted">{label}</span>
        <span className="block text-xl font-semibold">{value}</span>
        <span className="block text-xs text-muted">{detail}</span>
        {exact && (
          <span
            id={id}
            role="tooltip"
            className="invisible absolute top-full left-0 z-10 mt-1 rounded-md border border-line bg-card px-2.5 py-1.5 whitespace-nowrap text-ink shadow-lg group-hover:visible group-focus-visible:visible"
          >
            Exactly {exact}
          </span>
        )}
      </Link>
    </li>
  )
}
