import type { ComponentProps, ReactNode } from 'react'
import { formatCount } from '@/lib/format'
import { Button } from './ui'

/** Wide tables scroll inside their own box, which can be focused and scrolled with the keyboard. */
export function Table({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div
      role="region"
      aria-label={label}
      tabIndex={0}
      className="relative overflow-x-auto rounded-md border border-line bg-card"
    >
      <table className="w-full border-collapse text-left">{children}</table>
    </div>
  )
}

export function Th({ numeric, className = '', ...props }: ComponentProps<'th'> & { numeric?: boolean }) {
  return (
    <th
      scope="col"
      className={`border-b border-line bg-subtle px-3 py-(--row) font-medium whitespace-nowrap ${numeric ? 'text-right' : ''} ${className}`}
      {...props}
    />
  )
}

export function Td({ numeric, className = '', ...props }: ComponentProps<'td'> & { numeric?: boolean }) {
  return (
    <td
      className={`border-b border-line px-3 py-(--row) align-top ${numeric ? 'text-right whitespace-nowrap tabular-nums' : ''} ${className}`}
      {...props}
    />
  )
}

interface PagesProps {
  page: number
  pageSize: number
  total: number
  onChange: (page: number) => void
}

export function Pages({ page, pageSize, total, onChange }: PagesProps) {
  const last = Math.min(page * pageSize, total)
  return (
    <nav aria-label="Pages" className="flex items-center justify-between">
      <p className="text-muted">
        Rows {formatCount((page - 1) * pageSize + 1)} to {formatCount(last)} of {formatCount(total)}
      </p>
      <div className="flex gap-2">
        <Button disabled={page === 1} onClick={() => onChange(page - 1)}>
          Previous
        </Button>
        <Button disabled={last >= total} onClick={() => onChange(page + 1)}>
          Next
        </Button>
      </div>
    </nav>
  )
}
