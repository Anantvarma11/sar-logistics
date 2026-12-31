import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { meQuery, useCan } from '@/api/auth'
import { homeQuery } from '@/api/home'
import { QueryView } from '@/components/QueryView'
import { EmptyState, linkButton, PageHeader } from '@/components/ui'
import { DatasetLabel } from '@/features/dataset/DatasetLabel'
import { ActivityCard } from '@/features/home/ActivityCard'
import { AttentionCard } from '@/features/home/AttentionCard'
import { CrmCard } from '@/features/home/CrmCard'
import { KpiRow } from '@/features/home/KpiRow'
import { OverviewCard } from '@/features/home/OverviewCard'
import { NoticesButton } from '@/features/notices/NoticesButton'

/** Everything here comes from the same services as the pages it links to. */
export function HomePage() {
  const { data: user } = useQuery(meQuery)
  const can = useCan()
  const query = useQuery(homeQuery)
  const retry = () => void query.refetch()
  return (
    <>
      <PageHeader title={`Welcome, ${user?.display_name}`}>
        <div className="flex flex-wrap gap-2">
          <NoticesButton />
          {can('data.upload') && (
            <Link to="/data-hub/upload" className={linkButton('secondary')}>
              Upload data
            </Link>
          )}
          {can('crm.edit') && (
            <Link to="/crm?new=1" className={linkButton('primary')}>
              New enquiry
            </Link>
          )}
        </div>
      </PageHeader>
      <QueryView query={query}>
        {(home) => (
          <div aria-busy={query.isFetching}>
            {home.dataset?.status === 'ready' && <DatasetLabel batch={home.dataset.data} />}
            {home.kpis && <KpiRow section={home.kpis} onRetry={retry} />}
            <div className="grid gap-3 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
              {home.attention && <AttentionCard section={home.attention} onRetry={retry} />}
              {home.crm && <CrmCard section={home.crm} onRetry={retry} />}
            </div>
            {/* Each has the full width, because a short list beside a tall card leaves an empty box. */}
            <div className="mt-3 grid gap-3">
              {home.overview && <OverviewCard section={home.overview} onRetry={retry} />}
              {home.activity && <ActivityCard section={home.activity} onRetry={retry} />}
            </div>
            {Object.values(home).every((section) => section === null) && (
              <EmptyState title="There is nothing to show yet">
                Your account has no role that opens the Data Hub, Dashboard or CRM. An administrator can change that.
              </EmptyState>
            )}
          </div>
        )}
      </QueryView>
    </>
  )
}
