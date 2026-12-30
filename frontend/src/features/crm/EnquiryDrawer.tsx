import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useCan } from '@/api/auth'
import { enquiryQuery, type EnquiryDetail } from '@/api/enquiries'
import { Drawer } from '@/components/Drawer'
import { QueryView } from '@/components/QueryView'
import { Button, Card, SampleTag } from '@/components/ui'
import { formatDate, formatTime } from '@/lib/format'
import { EnquiryFields } from './EnquiryFields'
import { FollowUpDate, StageTag, volumeText } from './labels'
import { StageButtons } from './StageButtons'

export function EnquiryDrawer({ id, today, onClose }: { id: string; today: string; onClose: () => void }) {
  const query = useQuery(enquiryQuery(id))
  const [isEditing, setEditing] = useState(false)
  return (
    <Drawer title={query.data?.customer ?? 'Enquiry'} onClose={onClose}>
      <QueryView query={query}>
        {(enquiry) =>
          isEditing ? (
            <EnquiryFields
              today={today}
              enquiry={enquiry}
              onSaved={() => setEditing(false)}
              onCancel={() => setEditing(false)}
            />
          ) : (
            <Details enquiry={enquiry} onEdit={() => setEditing(true)} />
          )
        }
      </QueryView>
    </Drawer>
  )
}

function Details({ enquiry, onEdit }: { enquiry: EnquiryDetail; onEdit: () => void }) {
  const isOpen = enquiry.next_stages.length > 0
  const canEdit = useCan()('crm.edit')
  const rows = [
    ['Contact', enquiry.contact],
    ['Mode', enquiry.mode],
    ['Origin', enquiry.origin],
    ['Destination', enquiry.destination],
    ['Expected volume', volumeText(enquiry)],
    ['Owner', enquiry.owner_name],
    [
      'Follow-up',
      isOpen ? <FollowUpDate enquiry={enquiry} /> : `Not needed (was ${formatDate(enquiry.follow_up_date)})`,
    ],
  ] as const
  return (
    <>
      <Card className="space-y-3">
        <p className="flex items-center gap-2">
          <StageTag stage={enquiry.stage} /> {enquiry.is_sample && <SampleTag />}
        </p>
        <dl className="divide-y divide-line">
          {rows.map(([label, value]) => (
            <div key={label} className="flex justify-between gap-4 py-1.5">
              <dt className="text-muted">{label}</dt>
              <dd className="text-right break-words">{value}</dd>
            </div>
          ))}
        </dl>
        {isOpen ? (
          <div className="flex flex-wrap items-start justify-between gap-2">
            <StageButtons enquiry={enquiry} />
            {canEdit && (
              <Button compact onClick={onEdit}>
                Edit
              </Button>
            )}
          </div>
        ) : (
          <p className="text-muted">This enquiry is closed, so it can't be edited or moved.</p>
        )}
      </Card>
      <Card>
        <h3 className="mb-2 font-semibold">Stage history</h3>
        <ol aria-label="Stage history" className="divide-y divide-line">
          {enquiry.history.map((event) => (
            <li key={event.to_stage} className="flex flex-wrap justify-between gap-x-4 py-1.5">
              <span>{event.from_stage ? `${event.from_stage} → ${event.to_stage}` : 'Added as New'}</span>
              <span className="text-muted">
                {formatTime(event.created_at)}, {event.changed_by}
              </span>
            </li>
          ))}
        </ol>
      </Card>
    </>
  )
}
