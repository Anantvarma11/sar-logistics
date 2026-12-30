import type { ComponentProps, ReactNode } from 'react'

/** Wide tables scroll inside their own box, which can be focused and scrolled with the keyboard. */
export function Table({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="region" aria-label={label} tabIndex={0} className="relative overflow-x-auto rounded-md border border-line bg-card">
      <table className="w-full border-collapse text-left">{children}</table>
    </div>
  )
}

export function Th({ numeric, className = '', ...props }: ComponentProps<'th'> & { numeric?: boolean }) {
  return (
    <th
      scope="col"
      className={`border-b border-line bg-subtle px-3 py-2 font-medium whitespace-nowrap ${numeric ? 'text-right' : ''} ${className}`}
      {...props}
    />
  )
}

export function Td({ numeric, className = '', ...props }: ComponentProps<'td'> & { numeric?: boolean }) {
  return (
    <td
      className={`border-b border-line px-3 py-2 align-top ${numeric ? 'text-right whitespace-nowrap tabular-nums' : ''} ${className}`}
      {...props}
    />
  )
}
