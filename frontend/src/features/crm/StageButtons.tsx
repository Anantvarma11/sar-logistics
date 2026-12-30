import { useEffect, useId, useRef, useState } from 'react'
import { useCan } from '@/api/auth'
import { useEnquiryRefresh, useMoveEnquiry, type Enquiry, type Stage } from '@/api/enquiries'
import { Button } from '@/components/ui'

/** Only the moves the server allows. Won and Lost can't be undone, so they ask first. */
export function StageButtons({ enquiry }: { enquiry: Enquiry }) {
  const move = useMoveEnquiry(enquiry)
  const refresh = useEnquiryRefresh()
  const [asking, setAsking] = useState<Stage | null>(null)
  const canEdit = useCan()('crm.edit')
  if (enquiry.next_stages.length === 0) return <span className="text-muted">Closed</span>
  if (!canEdit) return <span className="text-muted">View only</span>
  return (
    <div className="space-y-1.5">
      <div className="flex gap-1.5">
        {enquiry.next_stages.map((stage) => (
          <Button
            key={stage}
            compact
            className="whitespace-nowrap"
            aria-label={`Mark as ${stage}: ${enquiry.customer}`}
            disabled={move.isPending}
            onClick={() => (stage === 'Quoted' ? move.mutate(stage) : setAsking(stage))}
          >
            Mark as {stage}
          </Button>
        ))}
      </div>
      {move.isError && (
        <p role="alert" className="max-w-xs text-xs whitespace-normal text-bad">
          {move.error.message}{' '}
          <button type="button" className="underline" onClick={() => void refresh()}>
            Show the latest
          </button>
        </p>
      )}
      {asking && (
        <Confirm
          customer={enquiry.customer}
          stage={asking}
          onClose={(isSure) => {
            setAsking(null)
            if (isSure) move.mutate(asking)
          }}
        />
      )}
    </div>
  )
}

interface ConfirmProps {
  customer: string
  stage: Stage
  onClose: (isSure: boolean) => void
}

function Confirm({ customer, stage, onClose }: ConfirmProps) {
  const dialog = useRef<HTMLDialogElement>(null)
  const id = useId()
  useEffect(() => {
    if (!dialog.current?.open) dialog.current?.showModal()
  }, [])
  return (
    <dialog
      ref={dialog}
      aria-labelledby={id}
      onClose={(event) => {
        event.stopPropagation()
        onClose(event.currentTarget.returnValue === 'yes')
      }}
      className="m-auto w-full max-w-sm rounded-lg border border-line bg-card p-5 text-ink shadow-xl backdrop:bg-black/40"
    >
      <h2 id={id} className="font-semibold">
        Mark {customer} as {stage}?
      </h2>
      <p className="mt-2 whitespace-normal text-muted">
        It will leave the follow-up lists. It can't be edited or moved again.
      </p>
      <div className="mt-4 flex justify-end gap-2">
        <Button onClick={() => dialog.current?.close('')}>Cancel</Button>
        <Button variant="primary" onClick={() => dialog.current?.close('yes')}>
          Yes, mark as {stage}
        </Button>
      </div>
    </dialog>
  )
}
