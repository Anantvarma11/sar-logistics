import type { HistoryEvent } from '@/api/access'
import { formatTime } from '@/lib/format'
import { eventText } from './history'

export function HistoryList({ events }: { events: HistoryEvent[] }) {
  return (
    <ol aria-label="Recent activity" className="divide-y divide-line">
      {events.map((event) => (
        <li key={event.id} className="flex flex-wrap justify-between gap-x-4 py-1.5">
          <span>{eventText(event)}</span>
          <span className="text-muted">
            {formatTime(event.occurred_at)}, {event.actor_label}
          </span>
        </li>
      ))}
    </ol>
  )
}
