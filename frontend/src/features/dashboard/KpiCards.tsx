import type { ReactNode } from 'react'
import type { Kpis } from '@/api/dashboard'
import { formatCount, formatMonth, formatPercent, formatPoints, formatRupees, formatShort, plural } from '@/lib/format'

export function KpiCards({ kpis }: { kpis: Kpis }) {
  const days = kpis.avg_payment_days
  const change = kpis.change_from_previous_month
  const left = kpis.jobs_missing_financials
  const compare = (value: number, text: string) => change && <Compared value={value} text={text} month={change.month} />
  return (
    <dl className="mb-3 grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
      <Kpi label="Revenue" value={formatShort(kpis.revenue_paise)} detail={formatRupees(kpis.revenue_paise)}>
        {change && compare(change.revenue_paise, formatShort(Math.abs(change.revenue_paise)))}
      </Kpi>
      <Kpi label="Gross profit" value={formatShort(kpis.gp_paise)} detail={formatRupees(kpis.gp_paise)}>
        {change && compare(change.gp_paise, formatShort(Math.abs(change.gp_paise)))}
      </Kpi>
      <Kpi
        label="GP %"
        value={formatPercent(kpis.gp_pct)}
        detail={left ? `Leaves out ${plural(left, 'job')} without revenue or cost` : 'Total GP ÷ total revenue'}
      >
        {change?.gp_pct != null && compare(change.gp_pct, formatPoints(Math.abs(change.gp_pct)).replace('+', ''))}
      </Kpi>
      <Kpi label="Jobs" value={formatCount(kpis.jobs)} detail="Cleaned jobs only">
        {change && compare(change.jobs, formatCount(Math.abs(change.jobs)))}
      </Kpi>
      <Kpi label="Cost" value={formatShort(kpis.cost_paise)} detail={formatRupees(kpis.cost_paise)} />
      {days.status === 'unavailable' ? (
        <Kpi
          label="Invoice to payment"
          value={<span className="text-lg">Unavailable</span>}
          detail={`No ${days.missing_fields.map((f) => f.label.toLowerCase()).join(' or ')} column`}
        />
      ) : (
        <Kpi
          label="Invoice to payment"
          value={days.value === null ? <span className="text-lg">No paid jobs</span> : `${days.value} days`}
          detail={`Average of ${plural(days.paid_jobs ?? 0, 'paid job')}`}
        />
      )}
    </dl>
  )
}

interface KpiProps {
  label: string
  value: ReactNode
  detail: string
  children?: ReactNode
}

function Kpi({ label, value, detail, children }: KpiProps) {
  return (
    <div className="rounded-lg border border-line bg-card px-3 py-2.5">
      <dt className="text-muted">{label}</dt>
      <dd>
        <span className="flex min-h-8 items-center text-2xl font-semibold">{value}</span>
        <span className="block text-xs text-muted">{detail}</span>
        {children}
      </dd>
    </div>
  )
}

function Compared({ value, text, month }: { value: number; text: string; month: string }) {
  const words = value > 0 ? `▲ ${text} more than` : value < 0 ? `▼ ${text} less than` : 'Same as'
  return (
    <span className="mt-1 block text-xs">
      {words} {formatMonth(month)}
    </span>
  )
}
