import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { historyQuery, type HistoryFilters, type HistoryPage } from '@/api/security'
import { SelectField, TextField } from '@/components/form'
import { QueryView } from '@/components/QueryView'
import { Pages, Table, Td, Th } from '@/components/table'
import { Button, EmptyState } from '@/components/ui'
import { actionLabel, eventText } from '@/features/access/history'
import { formatTime } from '@/lib/format'

const EVERYTHING: HistoryFilters = { person: '', action: '', first_day: '', last_day: '' }

export function AuditHistory() {
  const [filters, setFilters] = useState(EVERYTHING)
  const [page, setPage] = useState(1)
  const query = useQuery({ ...historyQuery(filters, page), placeholderData: keepPreviousData })

  function change(changes: Partial<HistoryFilters>) {
    setFilters({ ...filters, ...changes })
    setPage(1)
  }

  return (
    <QueryView query={query}>
      {(history) => (
        <div className="space-y-3">
          <Filters filters={filters} history={history} onChange={change} />
          {history.events.length === 0 ? (
            <EmptyState title="Nothing matches these filters" />
          ) : (
            <Events history={history} />
          )}
          {history.total > history.page_size && (
            <Pages page={history.page} pageSize={history.page_size} total={history.total} onChange={setPage} />
          )}
          {history.recorded_since && (
            <p className="text-muted">
              Recorded since {formatTime(history.recorded_since)}. Nothing here can be changed or deleted in the app.
            </p>
          )}
        </div>
      )}
    </QueryView>
  )
}

interface FiltersProps {
  filters: HistoryFilters
  history: HistoryPage
  onChange: (changes: Partial<HistoryFilters>) => void
}

function Filters({ filters, history, onChange }: FiltersProps) {
  const isFiltered = Object.values(filters).some(Boolean)
  return (
    <div role="group" aria-label="Filters" className="grid items-end gap-3 sm:grid-cols-2 xl:grid-cols-5">
      <SelectField
        name="person"
        label="Person"
        value={filters.person}
        onChange={(event) => onChange({ person: event.target.value })}
      >
        <option value="">Everyone</option>
        {history.people.map(({ id, name }) => (
          <option key={id} value={id}>
            {name}
          </option>
        ))}
      </SelectField>
      <SelectField
        name="action"
        label="Action"
        value={filters.action}
        onChange={(event) => onChange({ action: event.target.value })}
      >
        <option value="">Every action</option>
        {history.actions.map((action) => (
          <option key={action} value={action}>
            {actionLabel(action)}
          </option>
        ))}
      </SelectField>
      <TextField
        name="first_day"
        label="From"
        type="date"
        value={filters.first_day}
        onChange={(event) => onChange({ first_day: event.target.value })}
      />
      <TextField
        name="last_day"
        label="To"
        type="date"
        value={filters.last_day}
        onChange={(event) => onChange({ last_day: event.target.value })}
      />
      <Button className="min-h-10" disabled={!isFiltered} onClick={() => onChange(EVERYTHING)}>
        Clear filters
      </Button>
    </div>
  )
}

function Events({ history }: { history: HistoryPage }) {
  return (
    <Table label="Audit history">
      <thead>
        <tr>
          <Th>When</Th>
          <Th>Who</Th>
          <Th>What</Th>
          <Th>About</Th>
        </tr>
      </thead>
      <tbody>
        {history.events.map((event) => (
          <tr key={event.id}>
            <Td className="whitespace-nowrap">{formatTime(event.occurred_at)}</Td>
            <Td>{event.actor_label}</Td>
            <Td>{eventText(event)}</Td>
            <Td>{event.target_label}</Td>
          </tr>
        ))}
      </tbody>
    </Table>
  )
}
