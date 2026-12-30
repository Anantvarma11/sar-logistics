import { Bar, BarChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Group } from '@/api/dashboard'
import { formatAxis, formatCount, formatPercent, formatRupees } from '@/lib/format'
import { valueLabel } from './selection'

const MEASURES = [
  { key: 'revenue_paise', title: 'Revenue' },
  { key: 'gp_paise', title: 'Gross profit' },
] as const

/** Two charts, each with its own title and scale, so neither needs a colour key to be read. */
export default function MonthlyChart({ rows, compact }: { rows: Group[]; compact?: boolean }) {
  const tick = { fill: 'var(--muted)', fontSize: 11 }
  return (
    <div className={`mt-2 grid gap-x-6 gap-y-2 ${compact ? 'sm:grid-cols-2' : 'lg:grid-cols-2'}`}>
      {MEASURES.map(({ key, title }) => (
        <figure key={key} className="min-w-0">
          <figcaption className="text-xs font-medium text-muted">{title}</figcaption>
          <div className={compact ? 'h-32' : 'h-44'}>
            <ResponsiveContainer>
              <BarChart data={rows} syncId="months" margin={{ top: 6, right: 4, bottom: 0, left: 0 }} title={`${title} by month`}>
                <CartesianGrid vertical={false} stroke="var(--line)" />
                <XAxis
                  dataKey="key"
                  tickFormatter={(value: string) => valueLabel('month', value).replace(/ \d\d(\d\d)$/, " '$1")}
                  interval="equidistantPreserveStart"
                  minTickGap={2}
                  tick={tick}
                  tickLine={false}
                  axisLine={false}
                />
                <YAxis width={compact ? 56 : 72} tickCount={4} tickFormatter={formatAxis} tick={tick} tickLine={false} axisLine={false} />
                <ReferenceLine y={0} stroke="var(--field)" />
                <Tooltip cursor={{ fill: 'var(--subtle)', stroke: 'none' }} content={<MonthTooltip />} isAnimationActive={false} />
                <Bar dataKey={key} fill="var(--chart)" maxBarSize={24} radius={[4, 4, 0, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </figure>
      ))}
    </div>
  )
}

function MonthTooltip({ active, payload }: { active?: boolean; payload?: { payload: Group }[] }) {
  const month = payload?.[0]?.payload
  if (!active || !month) return null
  return (
    <div className="rounded-md border border-line bg-card px-3 py-2 text-ink shadow-lg">
      <p className="font-semibold">{valueLabel('month', month.key)}</p>
      <p className="tabular-nums">{formatRupees(month.revenue_paise)} revenue</p>
      <p className="tabular-nums">{formatRupees(month.gp_paise)} gross profit</p>
      <p className="text-muted">
        {formatPercent(month.gp_pct)} GP, {formatCount(month.jobs)} jobs
      </p>
    </div>
  )
}
