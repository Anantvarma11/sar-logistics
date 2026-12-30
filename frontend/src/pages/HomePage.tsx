import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { STAGES, type CrmCounts } from '@/api/enquiries'
import { homeQuery, type Home } from '@/api/home'
import { QueryView } from '@/components/QueryView'
import { PageHeader } from '@/components/ui'
import { DatasetLabel } from '@/features/dataset/DatasetLabel'
import { EXCEPTION_LABEL } from '@/features/dashboard/selection'
import { formatCount, formatPercent, formatRupees, formatShort, plural } from '@/lib/format'

/** Everything here comes from the same services as the pages it links to. */
export function HomePage() {
  const query = useQuery(homeQuery)
  return (
    <>
      <PageHeader title="Home" />
      <QueryView query={query}>
        {({ dataset, crm }) => (
          <>
            {dataset && <DatasetLabel batch={dataset.batch} />}
            <div className="grid gap-4 lg:grid-cols-3">
              <DataHubBlock dataset={dataset} />
              <DashboardBlock dataset={dataset} />
              <CrmBlock counts={crm} />
            </div>
          </>
        )}
      </QueryView>
    </>
  )
}

function Block({ to, title, about, children }: { to: string; title: string; about: string; children: ReactNode }) {
  return (
    <section className="relative min-w-0 rounded-lg border border-line bg-card p-4 focus-within:border-accent hover:border-accent">
      <h2 className="text-lg font-semibold">
        {/* The link's area covers the whole block, while its name stays short for screen readers. */}
        <Link to={to} className="after:absolute after:inset-0 after:rounded-lg">
          {title} <span aria-hidden>→</span>
        </Link>
      </h2>
      <p className="mb-3 text-muted">{about}</p>
      {children}
    </section>
  )
}

function Figures({ rows }: { rows: [label: string, value: ReactNode, detail?: string][] }) {
  return (
    <dl className="divide-y divide-line">
      {rows.map(([label, value, detail]) => (
        <div key={label} className="flex items-baseline justify-between gap-4 py-2">
          <dt>{label}</dt>
          <dd className="text-right font-semibold">
            {value}
            {detail && <span className="block text-xs font-normal text-muted">{detail}</span>}
          </dd>
        </div>
      ))}
    </dl>
  )
}

const NoDataset = () => <p className="text-muted">Unavailable. No dataset has been loaded yet.</p>

function DataHubBlock({ dataset }: { dataset: Home['dataset'] }) {
  return (
    <Block to="/data-hub" title="Data Hub" about="What was wrong in the file, and what was done about it">
      {dataset ? (
        <Figures
          rows={[
            ['Rows received', formatCount(dataset.batch.rows_received!)],
            ['Usable jobs', formatCount(dataset.batch.rows_accepted!)],
            ['Excluded', formatCount(dataset.batch.rows_excluded!)],
            ['On hold', formatCount(dataset.batch.rows_held!)],
            [
              'Quality score',
              dataset.batch.quality_score_pct === null
                ? 'Unavailable'
                : `${dataset.batch.quality_score_pct.toFixed(1)}%`,
            ],
            ['Corrections for branches', formatCount(dataset.corrections)],
          ]}
        />
      ) : (
        <NoDataset />
      )}
    </Block>
  )
}

function DashboardBlock({ dataset }: { dataset: Home['dataset'] }) {
  if (!dataset)
    return (
      <Block to="/dashboard" title="Dashboard" about="Revenue, profit and what needs attention">
        <NoDataset />
      </Block>
    )
  const { kpis, exceptions } = dataset
  const days = kpis.avg_payment_days
  const cannot = exceptions.filter((item) => item.status === 'unavailable')
  const negative = exceptions.find((item) => item.key === 'negative_margin')!
  return (
    <Block to="/dashboard" title="Dashboard" about="Revenue, profit and what needs attention">
      <Figures
        rows={[
          ['Revenue', formatShort(kpis.revenue_paise), formatRupees(kpis.revenue_paise)],
          ['Gross profit', formatShort(kpis.gp_paise), formatRupees(kpis.gp_paise)],
          ['GP %', formatPercent(kpis.gp_pct)],
          [
            'Invoice to payment',
            days.status === 'unavailable' ? 'Unavailable' : days.value === null ? 'No paid jobs' : `${days.value} days`,
          ],
          ['Jobs with negative margin', formatCount(negative.count!)],
        ]}
      />
      {cannot.length > 0 && (
        <p className="border-t border-line pt-2 text-muted">
          Cannot be checked: {cannot.map((item) => EXCEPTION_LABEL[item.key].toLowerCase()).join(', ')}.
        </p>
      )}
    </Block>
  )
}

function CrmBlock({ counts }: { counts: CrmCounts }) {
  return (
    <Block to="/crm" title="CRM" about="Enquiries and follow-ups">
      {counts.total === 0 ? (
        <p className="text-muted">No enquiries yet. Open the CRM to add one.</p>
      ) : (
        <>
          <Figures
            rows={[
              ['Overdue follow-ups', formatCount(counts.follow_ups.overdue)],
              ['Due today', formatCount(counts.follow_ups.today)],
              ['Upcoming', formatCount(counts.follow_ups.upcoming)],
              ...STAGES.map((stage): [string, string] => [`Stage: ${stage}`, formatCount(counts.stages[stage])]),
            ]}
          />
          {counts.samples > 0 && (
            <p className="border-t border-line pt-2 text-muted">
              Includes {plural(counts.samples, 'sample enquiry', 'sample enquiries')}.
            </p>
          )}
        </>
      )}
    </Block>
  )
}
