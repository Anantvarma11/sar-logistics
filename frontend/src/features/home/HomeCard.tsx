import type { ReactNode } from 'react'
import { Link } from 'react-router'
import type { Section } from '@/api/home'
import { Button, Card } from '@/components/ui'

interface HomeCardProps<T> {
  title: string
  link?: { to: string; label: string }
  section: Section<T>
  onRetry: () => void
  children: (data: T) => ReactNode
}

/** One part of Home, with its own error, so the rest of the page still works. */
export function HomeCard<T>({ title, link, section, onRetry, children }: HomeCardProps<T>) {
  return (
    <Card className="min-w-0 py-3">
      <header className="mb-2 flex items-baseline justify-between gap-3">
        <h2 className="font-semibold">{title}</h2>
        {link && (
          <Link to={link.to} className="text-accent underline">
            {link.label}
          </Link>
        )}
      </header>
      {section.status === 'ready' && children(section.data)}
      {section.status === 'empty' && (
        <p className="text-muted">
          No dataset available.{' '}
          <Link to="/settings/access/requests?new=1" className="text-accent underline">
            Request access
          </Link>
        </p>
      )}
      {section.status === 'error' && <SectionError onRetry={onRetry} />}
    </Card>
  )
}

export function SectionError({ onRetry }: { onRetry: () => void }) {
  return (
    <div role="alert" className="flex flex-wrap items-center justify-between gap-3">
      <p>
        <strong className="text-bad">Error:</strong> This part couldn't be loaded.
      </p>
      <Button compact onClick={onRetry}>
        Retry
      </Button>
    </div>
  )
}
