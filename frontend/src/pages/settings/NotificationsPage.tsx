import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { meQuery } from '@/api/auth'
import { noticesQuery, useMarkRead, useSwitch, type Notice, type NoticePage } from '@/api/notices'
import { FormError } from '@/components/form'
import { QueryView } from '@/components/QueryView'
import { Pages } from '@/components/table'
import { Button, Card, EmptyState, Tag } from '@/components/ui'
import { SettingsFrame } from '@/layout/SettingsFrame'
import { formatTime } from '@/lib/format'

export function NotificationsPage() {
  const [page, setPage] = useState(1)
  const query = useQuery({ ...noticesQuery(page), placeholderData: keepPreviousData })
  const { data: user } = useQuery(meQuery)
  const markRead = useMarkRead()
  return (
    <SettingsFrame
      title="Notifications"
      purpose="Notices inside this app. Email, SMS and WhatsApp are not connected, so nothing is sent to you anywhere else."
      action={
        query.data &&
        query.data.unread > 0 && (
          <Button disabled={markRead.isPending} onClick={() => markRead.mutate(undefined)}>
            Mark all as read
          </Button>
        )
      }
    >
      <QueryView query={query}>
        {(data) => (
          <div className="space-y-4">
            {user?.is_shared && (
              <p className="text-muted">
                Several people use this account. A notice that one of them reads is read for everyone.
              </p>
            )}
            <FormError error={markRead.error} />
            {data.notices.length === 0 ? (
              <EmptyState title="No notices yet">
                They appear when a request changes or your account does. Overdue follow-ups are on Home.
              </EmptyState>
            ) : (
              <Card>
                <ul aria-label="Notices" className="divide-y divide-line">
                  {data.notices.map((notice) => (
                    <NoticeLine key={notice.id} notice={notice} onRead={() => markRead.mutate(notice.id)} />
                  ))}
                </ul>
              </Card>
            )}
            {data.total > data.page_size && (
              <Pages page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage} />
            )}
            <Switches switches={data.switches} />
          </div>
        )}
      </QueryView>
    </SettingsFrame>
  )
}

function NoticeLine({ notice, onRead }: { notice: Notice; onRead: () => void }) {
  const isUnread = notice.read_at === null
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-2">
      <div className="min-w-0">
        <Link
          to={notice.link}
          onClick={() => isUnread && onRead()}
          className={`break-words text-accent underline ${isUnread ? 'font-semibold' : ''}`}
        >
          {notice.text}
        </Link>
        <span className="block text-muted">{formatTime(notice.created_at)}</span>
      </div>
      {isUnread && (
        <span className="flex items-center gap-2">
          <Tag look="border-accent text-accent">Unread</Tag>
          <Button compact aria-label={`Mark as read: ${notice.text}`} onClick={onRead}>
            Mark as read
          </Button>
        </span>
      )}
    </li>
  )
}

function Switches({ switches }: { switches: NoticePage['switches'] }) {
  const change = useSwitch()
  return (
    <Card role="group" aria-label="Tell me when" className="space-y-1">
      <h2 className="font-semibold">Tell me when</h2>
      {switches.map(({ kind, label, is_on, can_mute }) => (
        <label key={kind} className="flex items-start gap-3 py-1.5">
          <input
            type="checkbox"
            checked={is_on}
            disabled={!can_mute || change.isPending}
            onChange={() => change.mutate({ kind, is_on: !is_on })}
            className="mt-1 accent-(--accent)"
          />
          <span>
            {label}
            {!can_mute && <span className="block text-muted">Always on, for your own safety.</span>}
          </span>
        </label>
      ))}
      <p className="text-muted">A switch applies to new notices, and is saved at once.</p>
      <FormError error={change.error} />
    </Card>
  )
}
