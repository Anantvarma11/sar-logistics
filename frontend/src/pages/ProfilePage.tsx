import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { profileQuery } from '@/api/profile'
import { requestsQuery } from '@/api/requests'
import { QueryView } from '@/components/QueryView'
import { Tabs, useTab } from '@/components/Tabs'
import { Button, Card, EmptyState, PageHeader } from '@/components/ui'
import { NewRequestDrawer } from '@/features/access/NewRequestDrawer'
import { PermissionList } from '@/features/access/PermissionList'
import { REQUEST_STATUS, RequestCard } from '@/features/access/RequestCard'
import { ActivityTab } from '@/features/profile/ActivityTab'
import { OverviewTab } from '@/features/profile/OverviewTab'

const TABS = [
  { key: 'overview', label: 'Overview' },
  { key: 'permissions', label: 'Roles & Permissions' },
  { key: 'requests', label: 'Access Requests' },
  { key: 'activity', label: 'Activity' },
] as const

export function ProfilePage() {
  const tab = useTab(TABS)
  const query = useQuery(profileQuery)
  return (
    <>
      <PageHeader title="My Profile" />
      <Tabs label="Profile sections" tabs={TABS} current={tab} />
      <QueryView query={query}>
        {(profile) => {
          if (tab === 'requests') return <MyRequests />
          if (tab === 'activity') return <ActivityTab />
          if (tab === 'overview') return <OverviewTab profile={profile} />
          return (
            <Card className="max-w-3xl">
              <h2 className="mb-2 font-semibold">What you can do</h2>
              <PermissionList permissions={profile.permissions} />
            </Card>
          )
        }}
      </QueryView>
    </>
  )
}

/** One's own requests under each of the four statuses. */
function MyRequests() {
  const query = useQuery(requestsQuery(true))
  const [isAdding, setAdding] = useState(false)
  const statuses = Object.entries(REQUEST_STATUS)
  return (
    <div className="max-w-3xl space-y-4">
      <Button variant="primary" onClick={() => setAdding(true)}>
        New request
      </Button>
      <QueryView query={query}>
        {({ requests }) =>
          requests.length === 0 ? (
            <EmptyState title="You haven't asked for anything yet">
              Ask for a role when a page or button you need is closed to you.
            </EmptyState>
          ) : (
            statuses.map(([status, label]) => {
              const found = requests.filter((request) => request.status === status)
              return (
                <section key={status} className="space-y-2">
                  <h2 className="font-semibold">
                    {label} ({found.length})
                  </h2>
                  {found.map((request) => (
                    <RequestCard key={request.id} request={request} />
                  ))}
                </section>
              )
            })
          )
        }
      </QueryView>
      {isAdding && <NewRequestDrawer onClose={() => setAdding(false)} onSent={() => setAdding(false)} />}
    </div>
  )
}
