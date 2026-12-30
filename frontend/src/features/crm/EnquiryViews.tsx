import { SampleTag } from '@/components/ui'
import { STAGES, type Enquiry } from '@/api/enquiries'
import { Table, Td, Th } from '@/components/table'
import { formatCount } from '@/lib/format'
import { FollowUpDate, StageTag, volumeText } from './labels'
import { StageButtons } from './StageButtons'

interface ViewProps {
  enquiries: Enquiry[]
  onOpen: (id: string) => void
}

function OpenButton({ enquiry, onOpen }: { enquiry: Enquiry; onOpen: (id: string) => void }) {
  return (
    <>
      <button
        type="button"
        className="text-left font-medium break-words underline decoration-dotted underline-offset-4 hover:decoration-solid"
        onClick={() => onOpen(enquiry.id)}
      >
        {enquiry.customer}
      </button>{' '}
      {enquiry.is_sample && <SampleTag />}
    </>
  )
}

export function EnquiryTable({ enquiries, onOpen }: ViewProps) {
  return (
    <Table label="Enquiries">
      <thead>
        <tr>
          <Th>Customer</Th>
          <Th>Follow-up</Th>
          <Th>Stage</Th>
          <Th>Next step</Th>
          <Th>Route</Th>
          <Th>Mode</Th>
          <Th>Expected volume</Th>
          <Th>Owner</Th>
        </tr>
      </thead>
      <tbody>
        {enquiries.map((enquiry) => (
          <tr key={enquiry.id}>
            <Td className="min-w-48">
              <OpenButton enquiry={enquiry} onOpen={onOpen} />
            </Td>
            <Td>
              <FollowUpDate enquiry={enquiry} />
            </Td>
            <Td>
              <StageTag stage={enquiry.stage} />
            </Td>
            <Td className="whitespace-nowrap">
              <StageButtons enquiry={enquiry} />
            </Td>
            <Td className="min-w-40">
              {enquiry.origin} → {enquiry.destination}
            </Td>
            <Td>{enquiry.mode}</Td>
            <Td className="whitespace-nowrap">{volumeText(enquiry)}</Td>
            <Td>{enquiry.owner_name}</Td>
          </tr>
        ))}
      </tbody>
    </Table>
  )
}

/** The same rows as the list, in a column for each stage. */
export function Pipeline({ enquiries, onOpen }: ViewProps) {
  return (
    <div className="grid items-start gap-3 md:grid-cols-2 xl:grid-cols-4">
      {STAGES.map((stage) => {
        const inStage = enquiries.filter((enquiry) => enquiry.stage === stage)
        return (
          <section key={stage} aria-label={stage} className="min-w-0 rounded-lg border border-line bg-subtle p-3">
            <h2 className="mb-2 flex justify-between font-semibold">
              {stage} <span className="tabular-nums">{formatCount(inStage.length)}</span>
            </h2>
            {inStage.length === 0 && <p className="text-muted">None</p>}
            <ul className="space-y-2">
              {inStage.map((enquiry) => (
                <li key={enquiry.id} className="space-y-1.5 rounded-md border border-line bg-card p-3">
                  <p>
                    <OpenButton enquiry={enquiry} onOpen={onOpen} />
                  </p>
                  <p className="break-words text-muted">
                    {enquiry.mode}: {enquiry.origin} → {enquiry.destination}, {volumeText(enquiry)}
                  </p>
                  {enquiry.follow_up && (
                    <p>
                      <FollowUpDate enquiry={enquiry} />
                    </p>
                  )}
                  {enquiry.next_stages.length > 0 && <StageButtons enquiry={enquiry} />}
                </li>
              ))}
            </ul>
          </section>
        )
      })}
    </div>
  )
}
