import type { AccessRequest, RequestStatus } from '@/api/requests'
import { Tabs, useTab, type Tab } from '@/components/Tabs'
import { EmptyState } from '@/components/ui'
import { REQUEST_STATUS, RequestCard } from './RequestCard'

const STATUSES = Object.keys(REQUEST_STATUS) as RequestStatus[]

/** Requests by status, each with its count. People who decide get their own list first. */
export function RequestTabs({ requests, canDecide }: { requests: AccessRequest[]; canDecide: boolean }) {
  const lists: { key: string; label: string; requests: AccessRequest[] }[] = STATUSES.map((status) => ({
    key: status,
    label: REQUEST_STATUS[status],
    requests: requests.filter((request) => request.status === status),
  }))
  if (canDecide) {
    const waiting = requests.filter((request) => request.waits_for_me)
    lists.unshift({ key: 'waiting', label: 'Waiting for me', requests: waiting })
  }
  const tabs: Tab<string>[] = lists.map(({ key, label, requests }) => ({ key, label, count: requests.length }))
  const current = useTab(tabs)
  const shown = lists.find(({ key }) => key === current)!
  return (
    <>
      <Tabs label="Requests by status" tabs={tabs} current={current} />
      {shown.requests.length === 0 ? (
        <EmptyState title={current === 'waiting' ? 'Nothing is waiting for you' : `No requests are ${shown.label}`} />
      ) : (
        <div className="grid gap-3">
          {shown.requests.map((request) => (
            <RequestCard key={request.id} request={request} />
          ))}
        </div>
      )}
    </>
  )
}
