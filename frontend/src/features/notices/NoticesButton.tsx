import { useQuery } from '@tanstack/react-query'
import { Bell } from 'lucide-react'
import { Link } from 'react-router'
import { unreadQuery } from '@/api/notices'
import { linkButton } from '@/components/ui'
import { formatCount } from '@/lib/format'

export function NoticesButton() {
  const { data } = useQuery(unreadQuery)
  return (
    <Link to="/settings/notifications" className={linkButton('secondary')}>
      <Bell size={16} aria-hidden /> Notices
      {data && data.unread > 0 && (
        <span className="rounded-full bg-accent px-1.5 text-xs text-on-accent">
          {formatCount(data.unread)}
          <span className="sr-only"> unread</span>
        </span>
      )}
    </Link>
  )
}
