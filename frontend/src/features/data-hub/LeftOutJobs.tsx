import { useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router'
import { recordsQuery, type BatchSummary, type RowStatus } from '@/api/batches'
import { QueryView } from '@/components/QueryView'
import { Card } from '@/components/ui'
import { Table, Td, Th } from '@/components/table'
import { withParams } from '@/features/dataset/useDataset'
import { cellText, RuleTag } from './labels'

const SHOWN = 10

/** Every row that isn't in the totals, with the reason, so nothing disappears silently. */
export function LeftOutJobs({ batch }: { batch: BatchSummary }) {
  return (
    <Card>
      <h2 className="font-semibold">Left out of the totals</h2>
      <div className="mt-3 space-y-5">
        <Group
          batch={batch}
          status="held"
          count={batch.rows_held ?? 0}
          title="On hold until a question is answered"
          none="No job is on hold in this file."
        />
        <Group
          batch={batch}
          status="excluded"
          count={batch.rows_excluded ?? 0}
          title="Excluded as extra copies"
          none="No row was excluded."
        />
      </div>
    </Card>
  )
}

interface GroupProps {
  batch: BatchSummary
  status: RowStatus
  count: number
  title: string
  none: string
}

function Group({ batch, status, count, title, none }: GroupProps) {
  const [params] = useSearchParams()
  const query = useQuery(recordsQuery(batch.id, { row_status: status, page_size: String(SHOWN) }))
  return (
    <section>
      <h3 className="mb-2 font-medium">
        {title}: {count}
      </h3>
      {count === 0 ? (
        <p className="text-muted">{none}</p>
      ) : (
        <QueryView query={query}>
          {(page) => (
            <Table label={title}>
              <thead>
                <tr>
                  <Th numeric>Row</Th>
                  <Th>Job</Th>
                  <Th numeric>Revenue</Th>
                  <Th>Reason</Th>
                </tr>
              </thead>
              <tbody>
                {page.rows.map((row) => (
                  <tr key={row.row_number}>
                    <Td numeric>{row.row_number}</Td>
                    <Td>{cellText('job_no', row.cells.job_no!, null)}</Td>
                    <Td numeric>{cellText('revenue_paise', row.cells.revenue_paise!, row.currency)}</Td>
                    <Td className="min-w-72">
                      {row.issues
                        .filter((issue) => issue.action === status)
                        .map((issue) => (
                          <p key={issue.rule_code + issue.reason}>
                            <RuleTag code={issue.rule_code} title={issue.title} /> {issue.reason}
                          </p>
                        ))}
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </QueryView>
      )}
      {count > SHOWN && (
        <Link
          to={withParams(params, { tab: 'records', row_status: status, rule: null, page: null })}
          className="mt-2 inline-block text-accent underline"
        >
          See all {count} in Records
        </Link>
      )}
    </section>
  )
}
