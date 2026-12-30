import { useQuery } from '@tanstack/react-query'
import type { FormEvent } from 'react'
import { Link } from 'react-router'
import { supportRequestQuery, useSupportAction, type SupportDetail } from '@/api/support'
import { Drawer } from '@/components/Drawer'
import { Facts } from '@/components/Facts'
import { FormError, TextArea, useUnsaved, type Unsaved } from '@/components/form'
import { QueryView } from '@/components/QueryView'
import { Button, Card } from '@/components/ui'
import { formatTime } from '@/lib/format'
import { CATEGORY, SupportTag } from './labels'

export function SupportDrawer({ id, onClose }: { id: string; onClose: () => void }) {
  const query = useQuery(supportRequestQuery(id))
  const unsaved = useUnsaved()
  return (
    <Drawer title={query.data?.subject ?? 'Support request'} unsaved={unsaved} onClose={onClose}>
      <QueryView query={query}>
        {(request) => (
          <>
            <Card>
              <SupportTag status={request.status} />
              <Facts
                rows={[
                  ['About', CATEGORY[request.category]],
                  ['Asked by', request.is_mine ? 'You' : request.requester_name],
                  ['Sent', formatTime(request.created_at)],
                  ...(request.assigned_to ? [['Handled by', request.assigned_to] as const] : []),
                  ...(request.related_page
                    ? [
                        [
                          'Page',
                          <Link key="page" to={request.related_page} className="text-accent underline">
                            {request.related_page}
                          </Link>,
                        ] as const,
                      ]
                    : []),
                  ...(request.resolved_at ? [['Resolved', formatTime(request.resolved_at)] as const] : []),
                ]}
              />
            </Card>
            <Card>
              <h3 className="mb-2 font-semibold">Messages</h3>
              <ol aria-label="Messages" className="divide-y divide-line">
                {request.messages.map((message) => (
                  <li key={message.id} className="py-2">
                    <p className="text-muted">
                      {message.author_name}, {formatTime(message.created_at)}
                    </p>
                    <p className="break-words whitespace-pre-wrap">{message.body}</p>
                  </li>
                ))}
              </ol>
            </Card>
            <Answer key={request.messages.length} request={request} unsaved={unsaved} />
          </>
        )}
      </QueryView>
    </Drawer>
  )
}

/** A resolved request can only be opened again, and that needs a message. */
function Answer({ request, unsaved }: { request: SupportDetail; unsaved: Unsaved }) {
  const act = useSupportAction(request.id)
  const isResolved = request.status === 'resolved'

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const message = String(new FormData(event.currentTarget).get('message'))
    act.mutate({ action: isResolved ? 'reopen' : 'messages', message }, { onSuccess: unsaved.clear })
  }

  return (
    <form onSubmit={submit} onChange={unsaved.mark} className="space-y-3">
      <TextArea
        name="message"
        label={isResolved ? 'What is still wrong?' : 'Your message'}
        rows={3}
        required
        maxLength={2000}
      />
      <FormError error={act.error} />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" variant="primary" disabled={act.isPending}>
          {isResolved ? 'Open again' : 'Send message'}
        </Button>
        {request.can_handle && request.status === 'open' && (
          <Button disabled={act.isPending} onClick={() => act.mutate({ action: 'start' })}>
            Start work
          </Button>
        )}
        {request.can_handle && request.status === 'in_progress' && (
          <Button disabled={act.isPending} onClick={() => act.mutate({ action: 'resolve' })}>
            Mark as resolved
          </Button>
        )}
      </div>
    </form>
  )
}
