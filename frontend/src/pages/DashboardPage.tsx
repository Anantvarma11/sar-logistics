import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { dashboardQuery, type Dashboard, type ExceptionKey } from '@/api/dashboard'
import { Button, EmptyState, ErrorMessage, Loading, PageHeader } from '@/components/ui'
import { FilterBar } from '@/features/dashboard/FilterBar'
import { JobsDrawer, type Drill } from '@/features/dashboard/JobsDrawer'
import { KpiCards } from '@/features/dashboard/KpiCards'
import { MonthlyCard } from '@/features/dashboard/MonthlyCard'
import { NeedsAttention } from '@/features/dashboard/NeedsAttention'
import { RankTable, type OpenJobs } from '@/features/dashboard/RankTable'
import { clearFilters, EXCEPTION_LABEL, FILTER_LABEL, readSelection, valueLabel } from '@/features/dashboard/selection'
import { DatasetLabel } from '@/features/dataset/DatasetLabel'
import { useDatasetId, withParams } from '@/features/dataset/useDataset'
import { plural } from '@/lib/format'

export function DashboardPage() {
  const batchId = useDatasetId()
  return (
    <>
      <PageHeader title="Dashboard" />
      {batchId ? (
        <Figures batchId={batchId} />
      ) : (
        <EmptyState title="No dataset has been loaded yet">
          <Link to="/data-hub/upload" className="text-accent underline">
            Upload an Excel or CSV file
          </Link>{' '}
          to start.
        </EmptyState>
      )}
    </>
  )
}

function Figures({ batchId }: { batchId: string }) {
  const [params, setParams] = useSearchParams()
  const selection = readSelection(params)
  // Home links straight to a list, such as ?jobs=no_customer
  const [drill, setDrill] = useState<Drill | null>(() => {
    const key = params.get('jobs') as ExceptionKey | null
    return key && key in EXCEPTION_LABEL ? { title: EXCEPTION_LABEL[key], within: selection, exception: key } : null
  })
  const closeDrill = () => {
    setDrill(null)
    if (params.has('jobs')) setParams(withParams(params, { jobs: null }), { replace: true })
  }
  const query = useQuery(dashboardQuery(batchId, selection))
  const clear = <Button onClick={() => setParams(clearFilters(params))}>Clear filters</Button>

  // After an error, older figures would look like the answer to the new filters.
  if (query.error)
    return (
      <div className="space-y-3">
        <ErrorMessage message={query.error.message} onRetry={() => void query.refetch()} />
        {Object.keys(selection).length > 0 && clear}
      </div>
    )
  if (!query.data) return <Loading />

  const data = query.data
  const openJobs: OpenJobs = (name, value) => {
    // The clicked value replaces its own filter, and is already in the title.
    const { [name]: _, ...within } = data.filters.applied
    setDrill({ title: `${FILTER_LABEL[name]}: ${valueLabel(name, value)}`, within, clicked: { [name]: [value] } })
  }
  const openException = (key: ExceptionKey) =>
    setDrill({ title: EXCEPTION_LABEL[key], within: data.filters.applied, exception: key })

  return (
    <>
      <DatasetLabel batch={data.batch} />
      <FilterBar filters={data.filters} />
      <div aria-busy={query.isPlaceholderData} className={query.isPlaceholderData ? 'opacity-50' : ''}>
        {data.kpis.jobs === 0 ? (
          <EmptyState title="No jobs match these filters">{clear}</EmptyState>
        ) : (
          <Panels data={data} onOpen={openJobs} onOpenException={openException} />
        )}
      </div>
      {drill && <JobsDrawer batchId={data.batch.id} drill={drill} onClose={closeDrill} />}
    </>
  )
}

interface PanelsProps {
  data: Dashboard
  onOpen: OpenJobs
  onOpenException: (key: ExceptionKey) => void
}

function Panels({ data, onOpen, onOpenException }: PanelsProps) {
  const shared = { overall: data.kpis, onOpen }
  return (
    <>
      <KpiCards kpis={data.kpis} />
      <div className="grid gap-3 xl:grid-cols-[minmax(0,1fr)_19rem]">
        <RankTable title="Zone ranking" name="zone" ranking={data.by_zone} {...shared} />
        <NeedsAttention data={data} onOpen={onOpenException} />
      </div>
      <div className="mt-3 grid gap-3">
        <MonthlyCard months={data.by_month} onOpen={onOpen} />
        <RankTable title="Branch comparison" name="branch" ranking={data.by_branch} {...shared} />
        <RankTable
          title="Salesperson ranking"
          name="salesperson"
          note="Some have few jobs, so compare the job counts too."
          ranking={data.by_salesperson}
          {...shared}
        />
        <RankTable title="Trade lanes" name="trade_lane" ranking={data.by_trade_lane} {...shared} />
      </div>
      {!!data.batch.rows_held && (
        <p className="mt-3 text-muted">
          {plural(data.batch.rows_held, 'job')} on hold in this file {data.batch.rows_held === 1 ? 'is' : 'are'} not
          counted. The reasons are in the Data Hub.
        </p>
      )}
    </>
  )
}
