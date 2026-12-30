import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { meQuery } from '@/api/auth'
import { homeQuery } from '@/api/home'
import { QueryView } from '@/components/QueryView'
import { linkButton, PageHeader } from '@/components/ui'
import { DatasetLabel } from '@/features/dataset/DatasetLabel'
import { ActivityCard } from '@/features/home/ActivityCard'
import { AttentionCard } from '@/features/home/AttentionCard'
import { CrmCard } from '@/features/home/CrmCard'
import { KpiRow } from '@/features/home/KpiRow'
import { OverviewCard } from '@/features/home/OverviewCard'

/** Everything here comes from the same services as the pages it links to. */
export function HomePage() {
  const { data: user } = useQuery(meQuery)
  const query = useQuery(homeQuery)
  const retry = () => void query.refetch()
  return (
    <>
      <PageHeader title={`Welcome, ${user?.display_name}`}>
        <div className="flex flex-wrap gap-2">
          <Link to="/data-hub/upload" className={linkButton('secondary')}>
            Upload data
          </Link>
          <Link to="/crm?new=1" className={linkButton('primary')}>
            New enquiry
          </Link>
        </div>
      </PageHeader>
      <QueryView query={query}>
        {(home) => (
          <div aria-busy={query.isFetching}>
            {home.dataset.status === 'ready' && <DatasetLabel batch={home.dataset.data} />}
            <KpiRow section={home.kpis} onRetry={retry} />
            <div className="grid gap-3 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
              <AttentionCard section={home.attention} onRetry={retry} />
              <CrmCard section={home.crm} onRetry={retry} />
              <OverviewCard section={home.overview} onRetry={retry} />
              <ActivityCard section={home.activity} onRetry={retry} />
            </div>
          </div>
        )}
      </QueryView>
    </>
  )
}
