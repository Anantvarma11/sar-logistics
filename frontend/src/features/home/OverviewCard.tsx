import { Link } from 'react-router'
import type { Home } from '@/api/home'
import { Table, Td, Th } from '@/components/table'
import { MonthlyFigures } from '@/features/dashboard/MonthlyCard'
import { formatCount, formatPercent, formatRupees, formatShort } from '@/lib/format'
import { HomeCard } from './HomeCard'

export function OverviewCard({ section, onRetry }: { section: NonNullable<Home['overview']>; onRetry: () => void }) {
  return (
    <HomeCard
      title="Business overview"
      link={{ to: '/dashboard', label: 'Open Dashboard' }}
      section={section}
      onRetry={onRetry}
    >
      {({ by_month, by_zone }) => (
        <div className="grid gap-x-8 gap-y-3 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <div>
            <MonthlyFigures months={by_month} compact />
          </div>
          <div>
            <h3 className="mb-1.5 text-xs font-medium text-muted">Top zones by revenue</h3>
            <Table label="Top zones">
              <thead>
                <tr>
                  <Th>Zone</Th>
                  <Th numeric>Jobs</Th>
                  <Th numeric>Revenue</Th>
                  <Th numeric>GP %</Th>
                </tr>
              </thead>
              <tbody>
                {by_zone.rows.map((zone) => (
                  <tr key={zone.key}>
                    <Td>
                      <Link
                        to={`/dashboard?${new URLSearchParams({ zone: zone.key })}`}
                        className="underline decoration-dotted underline-offset-4"
                      >
                        {zone.key}
                      </Link>
                    </Td>
                    <Td numeric>{formatCount(zone.jobs)}</Td>
                    <Td numeric title={formatRupees(zone.revenue_paise)}>
                      {formatShort(zone.revenue_paise)}
                    </Td>
                    <Td numeric>{formatPercent(zone.gp_pct)}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          </div>
        </div>
      )}
    </HomeCard>
  )
}
