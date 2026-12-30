import type { Enquiry, FollowUp, Stage } from '@/api/enquiries'
import { formatDate } from '@/lib/format'

export const FOLLOW_UP_LABEL: Record<FollowUp, string> = {
  overdue: 'Overdue',
  today: 'Due today',
  upcoming: 'Upcoming',
}

const FOLLOW_UP_LOOK: Record<FollowUp, string> = {
  overdue: 'border-bad text-bad',
  today: 'border-warn text-warn',
  upcoming: 'border-line text-muted',
}

const tag = 'inline-block rounded border px-1.5 text-xs whitespace-nowrap'

export function FollowUpDate({ enquiry }: { enquiry: Enquiry }) {
  if (!enquiry.follow_up) return <span className="text-muted">Not needed</span>
  return (
    <span className="whitespace-nowrap">
      {formatDate(enquiry.follow_up_date)}{' '}
      <span className={`${tag} ${FOLLOW_UP_LOOK[enquiry.follow_up]}`}>{FOLLOW_UP_LABEL[enquiry.follow_up]}</span>
    </span>
  )
}

export const SampleTag = () => <span className={`${tag} border-line text-muted`}>Sample</span>

const STAGE_LOOK: Record<Stage, string> = {
  New: 'border-field',
  Quoted: 'border-accent text-accent',
  Won: 'border-good text-good',
  Lost: 'border-field text-muted',
}

export const StageTag = ({ stage }: { stage: Stage }) => <span className={`${tag} ${STAGE_LOOK[stage]}`}>{stage}</span>

/** 12.50 CBM reads as 12.5 CBM. The value is only shortened for display. */
export const volumeText = ({ expected_volume, volume_unit }: Enquiry) =>
  `${Number(expected_volume).toLocaleString('en-IN', { maximumFractionDigits: 2 })} ${volume_unit}`
