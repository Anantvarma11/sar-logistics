import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { activityQuery } from '@/api/profile'
import { QueryView } from '@/components/QueryView'
import { Pages } from '@/components/table'
import { Card } from '@/components/ui'
import { HistoryList } from '@/features/access/HistoryList'
import { formatTime } from '@/lib/format'

export function ActivityTab() {
  const [page, setPage] = useState(1)
  const query = useQuery({ ...activityQuery(page), placeholderData: keepPreviousData })
  return (
    <QueryView query={query}>
      {({ events, total, page, page_size, recorded_since }) => (
        <div className="space-y-3">
          <Card>
            <HistoryList events={events} />
          </Card>
          {total > page_size && <Pages page={page} pageSize={page_size} total={total} onChange={setPage} />}
          {recorded_since && <p className="text-muted">Recorded since {formatTime(recorded_since)}.</p>}
        </div>
      )}
    </QueryView>
  )
}
