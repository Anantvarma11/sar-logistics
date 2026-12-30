import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { batchesQuery, type BatchSummary } from '@/api/batches'
import { QueryView } from '@/components/QueryView'
import { Table, Td, Th } from '@/components/table'
import { formatCount, formatTime } from '@/lib/format'

const count = (value: number | null) => (value === null ? 'None' : formatCount(value))

export function HistoryTab({ activeId }: { activeId: string }) {
  const query = useQuery(batchesQuery)
  return (
    <QueryView query={query}>
      {({ batches }) => (
        <Table label="Upload history">
          <thead>
            <tr>
              <Th>Time</Th>
              <Th>File</Th>
              <Th>Dataset</Th>
              <Th>Status</Th>
              <Th numeric>Received</Th>
              <Th numeric>Usable</Th>
              <Th numeric>Excluded</Th>
              <Th numeric>On hold</Th>
              <Th>Open</Th>
            </tr>
          </thead>
          <tbody>
            {batches.map((batch) => (
              <tr key={batch.id}>
                <Td className="whitespace-nowrap">{formatTime(batch.created_at)}</Td>
                <Td className="min-w-44 break-all">{batch.file_name}</Td>
                <Td className="whitespace-nowrap">{batch.is_shared ? 'SAR dataset' : 'Your upload'}</Td>
                <Td>{batch.status === 'completed' ? 'Processed' : `Failed. ${batch.error_message ?? ''}`}</Td>
                <Td numeric>{count(batch.rows_received)}</Td>
                <Td numeric>{count(batch.rows_accepted)}</Td>
                <Td numeric>{count(batch.rows_excluded)}</Td>
                <Td numeric>{count(batch.rows_held)}</Td>
                <Td className="whitespace-nowrap">
                  <OpenLink batch={batch} active={batch.id === activeId} />
                </Td>
              </tr>
            ))}
          </tbody>
        </Table>
      )}
    </QueryView>
  )
}

function OpenLink({ batch, active }: { batch: BatchSummary; active: boolean }) {
  if (active) return <strong className="font-medium">Showing now</strong>
  if (batch.status !== 'completed') return <span className="text-muted">No results</span>
  return (
    <Link to={{ search: `?batch=${batch.id}` }} className="text-accent underline">
      Open<span className="sr-only"> {batch.file_name}</span>
    </Link>
  )
}
