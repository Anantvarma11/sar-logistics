import { SampleTag } from '@/components/ui'
import { Link } from 'react-router'
import { STAGES, type CrmCounts, type Stage } from '@/api/enquiries'
import type { CrmSnapshot, Home } from '@/api/home'
import { FollowUpDate, StageTag } from '@/features/crm/labels'
import { formatCount, plural } from '@/lib/format'
import { HomeCard } from './HomeCard'

const COLOUR: Record<Stage, string> = { New: 'bg-chart/50', Quoted: 'bg-chart', Won: 'bg-good', Lost: 'bg-field' }

export function CrmCard({ section, onRetry }: { section: NonNullable<Home['crm']>; onRetry: () => void }) {
  return (
    <HomeCard title="CRM snapshot" link={{ to: '/crm', label: 'Open CRM' }} section={section} onRetry={onRetry}>
      {(crm) =>
        crm.counts.total === 0 ? (
          <p className="text-muted">
            No enquiries yet.{' '}
            <Link to="/crm?new=1" className="text-accent underline">
              New enquiry
            </Link>
          </p>
        ) : (
          <Snapshot crm={crm} />
        )
      }
    </HomeCard>
  )
}

function Snapshot({ crm: { counts, urgent } }: { crm: CrmSnapshot }) {
  return (
    <>
      <PipelineBar counts={counts} />
      <h3 className="mt-3 mb-1 text-xs font-medium text-muted">Most urgent follow-ups</h3>
      {urgent.length === 0 ? (
        <p className="text-muted">No open enquiry needs a follow-up.</p>
      ) : (
        <ul aria-label="Most urgent follow-ups" className="divide-y divide-line">
          {urgent.map((enquiry) => (
            <li key={enquiry.id} className="py-1.5">
              <p className="flex items-baseline justify-between gap-3">
                <Link
                  to={`/crm?enquiry=${enquiry.id}`}
                  className="min-w-0 font-medium break-words underline decoration-dotted underline-offset-4"
                >
                  {enquiry.customer}
                </Link>
                <span className="flex shrink-0 gap-1.5">
                  {enquiry.is_sample && <SampleTag />}
                  <StageTag stage={enquiry.stage} />
                </span>
              </p>
              <p className="flex flex-wrap justify-between gap-x-3">
                <FollowUpDate enquiry={enquiry} />
                {enquiry.days_overdue > 0 && (
                  <span className="text-muted">Overdue by {plural(enquiry.days_overdue, 'day')}</span>
                )}
              </p>
            </li>
          ))}
        </ul>
      )}
      {counts.samples > 0 && (
        <p className="border-t border-line pt-2 text-xs text-muted">
          Includes {plural(counts.samples, 'sample enquiry', 'sample enquiries')}.
        </p>
      )}
    </>
  )
}

/** The numbers and names carry the meaning. The bar only shows the proportions. */
function PipelineBar({ counts }: { counts: CrmCounts }) {
  return (
    <>
      <div aria-hidden className="flex h-2.5 gap-0.5 overflow-hidden rounded">
        {STAGES.filter((stage) => counts.stages[stage] > 0).map((stage) => (
          <span key={stage} className={COLOUR[stage]} style={{ flexGrow: counts.stages[stage] }} />
        ))}
      </div>
      <ul aria-label="Enquiries by stage" className="mt-1.5 grid grid-cols-4 gap-1">
        {STAGES.map((stage) => (
          <li key={stage}>
            <Link to={`/crm?stage=${stage}`} className="block rounded px-1 py-0.5 hover:bg-subtle">
              <span className="flex items-center gap-1.5 text-muted">
                <span aria-hidden className={`size-2 rounded-xs ${COLOUR[stage]}`} />
                {stage}
              </span>{' '}
              <span className="text-lg font-semibold">{formatCount(counts.stages[stage])}</span>
            </Link>
          </li>
        ))}
      </ul>
    </>
  )
}
