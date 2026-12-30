import { useQuery } from '@tanstack/react-query'
import { Download } from 'lucide-react'
import { correctionsQuery } from '@/api/batches'
import { QueryView } from '@/components/QueryView'
import { EmptyState } from '@/components/ui'
import { Table, Td, Th } from '@/components/table'
import { plural } from '@/lib/format'
import { RuleTag } from './labels'

export function CorrectionsTab({ batchId }: { batchId: string }) {
  const query = useQuery(correctionsQuery(batchId))
  return (
    <QueryView query={query}>
      {(list) =>
        list.count === 0 ? (
          <EmptyState title="Nothing to send back to branches" />
        ) : (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p>{plural(list.count, 'correction')} to make in the source files, grouped by zone code.</p>
              <a
                href={`/api/batches/${batchId}/corrections.csv`}
                download
                className="inline-flex min-h-9 items-center gap-2 rounded-md bg-accent px-3.5 py-1.5 font-medium text-on-accent hover:opacity-90"
              >
                <Download size={16} aria-hidden /> Download CSV
              </a>
            </div>
            {list.groups.map((group, index) => (
              <details key={group.zone_code} open={index === 0} className="group rounded-lg border border-line bg-card">
                <summary className="flex items-baseline gap-3 p-4">
                  <span
                    aria-hidden
                    className="text-muted transition-transform group-open:rotate-90 motion-reduce:transition-none"
                  >
                    ›
                  </span>
                  <span className="flex-1 font-medium">
                    {group.zone_code}
                    {group.zone && group.zone !== group.zone_code && (
                      <span className="font-normal text-muted"> {group.zone}</span>
                    )}
                  </span>
                  <span className="font-semibold tabular-nums">{group.count}</span>
                </summary>
                <div className="border-t border-line p-4">
                  <Table label={`Corrections for ${group.zone_code}`}>
                    <thead>
                      <tr>
                        <Th>Job</Th>
                        <Th numeric>Row</Th>
                        {list.has_branch && <Th>Branch</Th>}
                        <Th>Issue</Th>
                        <Th>In the file</Th>
                        <Th>Suggested</Th>
                        <Th>What to do</Th>
                      </tr>
                    </thead>
                    <tbody>
                      {group.items.map((item, itemIndex) => (
                        <tr key={itemIndex}>
                          <Td>{item.job_no ?? 'Missing'}</Td>
                          <Td numeric>{item.row_number ?? 'None'}</Td>
                          {list.has_branch && <Td>{item.branch ?? 'Missing'}</Td>}
                          <Td className="min-w-52">
                            <RuleTag code={item.rule_code} title={item.details} /> {item.issue}
                          </Td>
                          <Td>{item.raw_value ?? 'Empty'}</Td>
                          <Td>{item.suggested_value ?? 'No suggestion'}</Td>
                          <Td className="min-w-64">{item.what_to_do}</Td>
                        </tr>
                      ))}
                    </tbody>
                  </Table>
                </div>
              </details>
            ))}
          </div>
        )
      }
    </QueryView>
  )
}
