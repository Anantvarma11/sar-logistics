import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router'
import { useCan } from '@/api/auth'
import { requestsQuery } from '@/api/requests'
import { QueryView } from '@/components/QueryView'
import { Button, Tag } from '@/components/ui'
import { NewRequestDrawer } from '@/features/access/NewRequestDrawer'
import { RequestTabs } from '@/features/access/RequestTabs'
import { SettingsFrame } from '@/layout/SettingsFrame'

export function AccessRequestsPage() {
  const [params, setParams] = useSearchParams()
  const query = useQuery(requestsQuery(false))
  const canDecide = useCan()('requests.decide')
  const close = () => setParams({}, { replace: true })
  return (
    <SettingsFrame
      title="Access Requests"
      purpose={
        query.data?.sees_all
          ? 'Who asked for more access, and what was decided.'
          : 'What you asked for, and what was decided.'
      }
      action={
        <span className="flex items-center gap-3">
          {query.data?.sees_all && !canDecide && <Tag>View only</Tag>}
          <Button variant="primary" onClick={() => setParams({ new: '1' })}>
            New request
          </Button>
        </span>
      }
    >
      <QueryView query={query}>{({ requests }) => <RequestTabs requests={requests} canDecide={canDecide} />}</QueryView>
      {params.has('new') && (
        <NewRequestDrawer onClose={close} onSent={() => setParams({ tab: 'pending' }, { replace: true })} />
      )}
    </SettingsFrame>
  )
}
