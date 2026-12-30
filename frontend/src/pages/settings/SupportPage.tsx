import { useQuery } from '@tanstack/react-query'
import { useLocation, useSearchParams } from 'react-router'
import { supportQuery, type SupportRow, type SupportStatus } from '@/api/support'
import { QueryView } from '@/components/QueryView'
import { Table, Td, Th } from '@/components/table'
import { Tabs, useTab } from '@/components/Tabs'
import { Button, EmptyState } from '@/components/ui'
import { withParams } from '@/features/dataset/useDataset'
import { CATEGORY, SUPPORT_STATUS } from '@/features/support/labels'
import { NewSupportDrawer } from '@/features/support/NewSupportDrawer'
import { SupportDrawer } from '@/features/support/SupportDrawer'
import { SettingsFrame } from '@/layout/SettingsFrame'
import { formatTime } from '@/lib/format'

const STATUSES = Object.keys(SUPPORT_STATUS) as SupportStatus[]

export function SupportPage() {
  const [params, setParams] = useSearchParams()
  const query = useQuery(supportQuery)
  const state = useLocation().state as { from?: string } | null
  const from = state?.from ?? null
  // Opening and closing a panel keeps the page the visitor came from.
  const change = (changes: Record<string, string | null>, replace = false) =>
    setParams(withParams(params, changes), { replace, state })
  return (
    <SettingsFrame
      title="Support"
      purpose="Requests are saved in this app and answered by an administrator here. No email is sent and no outside help desk is connected."
      action={
        <Button variant="primary" onClick={() => change({ new: '1' })}>
          New request
        </Button>
      }
    >
      <QueryView query={query}>
        {({ sees_all, requests }) => (
          <Requests requests={requests} showsNames={sees_all} onOpen={(id) => change({ request: id })} />
        )}
      </QueryView>
      {params.has('new') && (
        <NewSupportDrawer
          from={from}
          onClose={() => change({ new: null }, true)}
          onSent={(sent) => change({ new: null, tab: null, request: sent.id }, true)}
        />
      )}
      {params.get('request') && (
        <SupportDrawer id={params.get('request')!} onClose={() => change({ request: null }, true)} />
      )}
    </SettingsFrame>
  )
}

interface RequestsProps {
  requests: SupportRow[]
  showsNames: boolean
  onOpen: (id: string) => void
}

function Requests({ requests, showsNames, onOpen }: RequestsProps) {
  const tabs = STATUSES.map((key) => ({
    key,
    label: SUPPORT_STATUS[key],
    count: requests.filter((request) => request.status === key).length,
  }))
  const current = useTab(tabs)
  const shown = requests.filter((request) => request.status === current)
  return (
    <>
      <Tabs label="Requests by status" tabs={tabs} current={current} />
      {shown.length === 0 ? (
        <EmptyState title={`No requests are ${SUPPORT_STATUS[current]}`} />
      ) : (
        <Table label="Support requests">
          <thead>
            <tr>
              <Th>Subject</Th>
              <Th>About</Th>
              {showsNames && <Th>Asked by</Th>}
              <Th>Last change</Th>
            </tr>
          </thead>
          <tbody>
            {shown.map((request) => (
              <tr key={request.id}>
                <Td className="min-w-48">
                  <button
                    type="button"
                    onClick={() => onOpen(request.id)}
                    className="text-left font-medium break-words text-accent underline"
                  >
                    {request.subject}
                  </button>
                </Td>
                <Td className="whitespace-nowrap">{CATEGORY[request.category]}</Td>
                {showsNames && <Td>{request.is_mine ? 'You' : request.requester_name}</Td>}
                <Td className="whitespace-nowrap">{formatTime(request.updated_at)}</Td>
              </tr>
            ))}
          </tbody>
        </Table>
      )}
    </>
  )
}
