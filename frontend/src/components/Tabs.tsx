import { Link, useSearchParams } from 'react-router'
import { formatCount } from '@/lib/format'

export interface Tab<T extends string> {
  key: T
  label: string
  count?: number
}

/** The tab in the address, or the first one. */
export function useTab<T extends string>(tabs: readonly Tab<T>[]): T {
  const wanted = useSearchParams()[0].get('tab')
  return tabs.find(({ key }) => key === wanted)?.key ?? tabs[0]!.key
}

/** Each tab is a link with its own address, so a refresh, Back and a direct link all work. */
export function Tabs<T extends string>({
  label,
  tabs,
  current,
}: {
  label: string
  tabs: readonly Tab<T>[]
  current: T
}) {
  return (
    <nav aria-label={label} className="mb-4 flex gap-1 overflow-x-auto border-b border-line">
      {tabs.map(({ key, label, count }, index) => (
        <Link
          key={key}
          to={{ search: index === 0 ? '' : `?tab=${key}` }}
          aria-current={current === key ? 'page' : undefined}
          className="border-b-2 border-transparent px-3 py-2 whitespace-nowrap text-muted -outline-offset-2 hover:text-ink aria-[current=page]:border-accent aria-[current=page]:font-medium aria-[current=page]:text-ink"
        >
          {label}
          {count !== undefined && ` (${formatCount(count)})`}
        </Link>
      ))}
    </nav>
  )
}
