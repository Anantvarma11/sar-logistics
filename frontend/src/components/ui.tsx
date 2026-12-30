import type { ComponentProps, ReactNode } from 'react'

type ButtonProps = ComponentProps<'button'> & { variant?: 'primary' | 'secondary'; compact?: boolean }

const LOOK = {
  primary: 'bg-accent text-on-accent hover:opacity-90',
  secondary: 'border border-line bg-card text-ink hover:bg-subtle',
}

/** The look of a button, also for links that start an action. */
export const linkButton = (variant: 'primary' | 'secondary', compact = false) =>
  `inline-flex items-center justify-center gap-2 rounded-md font-medium disabled:opacity-60 ${compact ? 'min-h-7 px-2 py-0.5 text-xs' : 'min-h-9 px-3.5 py-1.5'} ${LOOK[variant]}`

export function Button({ variant = 'secondary', compact, className = '', type = 'button', ...props }: ButtonProps) {
  return <button type={type} className={`${linkButton(variant, compact)} ${className}`} {...props} />
}

export function Card({ className = '', ...props }: ComponentProps<'section'>) {
  return <section className={`rounded-lg border border-line bg-card p-4 ${className}`} {...props} />
}

export function Tag({ look = 'border-line text-muted', ...props }: ComponentProps<'span'> & { look?: string }) {
  return <span className={`inline-block rounded border px-1.5 text-xs whitespace-nowrap ${look}`} {...props} />
}

export const SampleTag = () => <Tag>Sample</Tag>

export function PageHeader({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <header className="mb-5 flex flex-wrap items-center justify-between gap-3">
      <h1 className="text-xl font-semibold">{title}</h1>
      {children}
    </header>
  )
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <Card className="py-12 text-center">
      <p className="font-medium">{title}</p>
      {children && <div className="mx-auto mt-1 max-w-md text-muted">{children}</div>}
    </Card>
  )
}

export function ErrorMessage({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <Card role="alert" className="flex flex-wrap items-center justify-between gap-3">
      <p>
        <strong className="text-bad">Error:</strong> {message}
      </p>
      {onRetry && <Button onClick={onRetry}>Try again</Button>}
    </Card>
  )
}

export function Loading({ label = 'Loading' }: { label?: string }) {
  return (
    <div role="status" className="grid min-h-40 place-items-center text-muted">
      <span className="flex items-center gap-2">
        <span className="size-4 animate-spin rounded-full border-2 border-line border-t-accent motion-reduce:animate-none" />
        {label}…
      </span>
    </div>
  )
}
