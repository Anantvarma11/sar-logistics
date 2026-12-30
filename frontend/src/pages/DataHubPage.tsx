import { useQuery } from '@tanstack/react-query'
import { Link, useLocation, useSearchParams } from 'react-router'
import { useCan } from '@/api/auth'
import { qualityQuery, type QualityReport } from '@/api/batches'
import { EmptyState, ErrorMessage, linkButton, Loading, PageHeader } from '@/components/ui'
import { CorrectionsTab } from '@/features/data-hub/CorrectionsTab'
import { HistoryTab } from '@/features/data-hub/HistoryTab'
import { IssuesTab } from '@/features/data-hub/IssuesTab'
import { OverviewTab } from '@/features/data-hub/OverviewTab'
import { RecordsTab } from '@/features/data-hub/RecordsTab'
import { SummaryCards } from '@/features/data-hub/SummaryCards'
import { DatasetLabel } from '@/features/dataset/DatasetLabel'
import { useDatasetId } from '@/features/dataset/useDataset'

const TABS = [
  { key: 'overview', label: 'Overview' },
  { key: 'issues', label: 'Issues' },
  { key: 'records', label: 'Records' },
  { key: 'corrections', label: 'Send to branches' },
  { key: 'history', label: 'History' },
]

export function DataHubPage() {
  const batchId = useDatasetId()
  const can = useCan()
  return (
    <>
      <PageHeader title="Data Hub">
        {can('data.upload') && (
          <Link to="/data-hub/upload" className={linkButton('primary')}>
            Upload a file
          </Link>
        )}
      </PageHeader>
      {batchId ? (
        <Dataset batchId={batchId} />
      ) : (
        <EmptyState title="No dataset has been loaded yet">Upload an Excel or CSV file to start.</EmptyState>
      )}
    </>
  )
}

function Dataset({ batchId }: { batchId: string }) {
  const [params] = useSearchParams()
  const notice = (useLocation().state as { notice?: string } | null)?.notice
  const tab = TABS.find(({ key }) => key === params.get('tab'))?.key ?? 'overview'
  const query = useQuery(qualityQuery(batchId))

  if (query.error && !query.data) {
    return (
      <div className="space-y-3">
        <ErrorMessage message={query.error.message} onRetry={() => void query.refetch()} />
        {params.has('batch') && (
          <Link to="/data-hub" className="text-accent underline">
            Back to the SAR dataset
          </Link>
        )}
      </div>
    )
  }
  if (!query.data) return <Loading />

  // Moving to another tab keeps the dataset and starts with that tab's own defaults.
  const tabLink = (key: string) => {
    const next = new URLSearchParams()
    const batch = params.get('batch')
    if (batch) next.set('batch', batch)
    if (key !== 'overview') next.set('tab', key)
    return { search: next.toString() }
  }
  return (
    <>
      <DatasetLabel batch={query.data.batch} />
      {notice && (
        <p role="status" className="mb-4 rounded-md border border-line bg-subtle px-3 py-2">
          {notice}
        </p>
      )}
      <SummaryCards batch={query.data.batch} />
      <nav aria-label="Data Hub sections" className="mb-4 flex gap-1 overflow-x-auto border-b border-line">
        {TABS.map(({ key, label }) => (
          <Link
            key={key}
            to={tabLink(key)}
            aria-current={tab === key ? 'page' : undefined}
            className="border-b-2 border-transparent px-3 py-2 whitespace-nowrap text-muted -outline-offset-2 hover:text-ink aria-[current=page]:border-accent aria-[current=page]:font-medium aria-[current=page]:text-ink"
          >
            {label}
          </Link>
        ))}
      </nav>
      <TabContent tab={tab} report={query.data} />
    </>
  )
}

function TabContent({ tab, report }: { tab: string; report: QualityReport }) {
  if (tab === 'issues') return <IssuesTab report={report} />
  if (tab === 'records') return <RecordsTab report={report} />
  if (tab === 'corrections') return <CorrectionsTab batchId={report.batch.id} />
  if (tab === 'history') return <HistoryTab activeId={report.batch.id} />
  return <OverviewTab report={report} />
}
