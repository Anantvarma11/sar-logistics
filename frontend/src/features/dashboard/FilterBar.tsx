import { ChevronDown } from 'lucide-react'
import { useId } from 'react'
import { useSearchParams } from 'react-router'
import type { Dashboard, FilterName } from '@/api/dashboard'
import { Button } from '@/components/ui'
import { clearFilters, FILTER_LABEL, toggleValue, valueLabel } from './selection'

const ALWAYS: FilterName[] = ['month', 'zone', 'salesperson', 'shipment_type', 'branch', 'mode', 'direction']
const LESS_COMMON: FilterName[] = ['zone_code', 'trade_lane'] // shown only when an address uses them

// The router normally updates in the background, which would leave a ticked box unticked for a moment.
const NOW = { replace: true, flushSync: true }

const look =
  'inline-flex min-h-9 items-center gap-1.5 rounded-md border bg-card px-3 py-1.5 whitespace-nowrap max-w-64'

export function FilterBar({ filters }: { filters: Dashboard['filters'] }) {
  const [params, setParams] = useSearchParams()
  const reasons = Object.fromEntries(filters.unavailable.map(({ field, reason }) => [field, reason]))
  const names = [...ALWAYS, ...LESS_COMMON.filter((name) => params.has(name))]
  const isFiltered = names.some((name) => params.has(name))
  return (
    <div
      role="group"
      aria-label="Filters"
      className="sticky top-[61px] z-10 -mx-4 mb-3 flex gap-2 overflow-x-auto bg-page px-4 py-2 lg:top-0 lg:mx-0 lg:flex-wrap lg:overflow-visible lg:px-0"
    >
      {names.map((name) =>
        reasons[name] ? (
          <DisabledFilter key={name} label={FILTER_LABEL[name]} reason={reasons[name]} />
        ) : (
          <FilterMenu
            key={name}
            name={name}
            options={filters.options[name] ?? []}
            chosen={params.getAll(name)}
            onToggle={(value) => setParams(toggleValue(params, name, value), NOW)}
            onClear={() => setParams(clearFilters(params, [name]), NOW)}
          />
        ),
      )}
      {isFiltered && (
        <Button className="whitespace-nowrap" onClick={() => setParams(clearFilters(params), NOW)}>
          Clear filters
        </Button>
      )}
    </div>
  )
}

/** It can still be focused, so that the reason can be reached with the keyboard. */
function DisabledFilter({ label, reason }: { label: string; reason: string }) {
  const id = useId()
  return (
    <span className="group relative">
      <button
        type="button"
        aria-disabled="true"
        aria-describedby={id}
        className={`${look} border-dashed border-line text-muted hover:cursor-not-allowed`}
      >
        {label}
      </button>
      <span
        id={id}
        role="tooltip"
        className="pointer-events-none invisible z-30 rounded-md border border-line bg-card px-3 py-2 whitespace-nowrap text-ink shadow-lg group-focus-within:visible group-hover:visible max-lg:fixed max-lg:inset-x-4 max-lg:bottom-20 lg:absolute lg:top-full lg:left-0 lg:mt-1"
      >
        Unavailable. {reason}
      </span>
    </span>
  )
}

interface FilterMenuProps {
  name: FilterName
  options: string[]
  chosen: string[]
  onToggle: (value: string) => void
  onClear: () => void
}

function FilterMenu({ name, options, chosen, onToggle, onClear }: FilterMenuProps) {
  const id = `filter-${name}`
  const label = FILTER_LABEL[name]
  const summary = chosen.length === 1 ? valueLabel(name, chosen[0]!) : chosen.length ? `${chosen.length} selected` : 'All'
  return (
    <>
      <button
        type="button"
        popoverTarget={id}
        className={`${look} hover:bg-subtle ${chosen.length ? 'border-accent' : 'border-line'}`}
      >
        <span className="text-muted">{label}:</span>
        <span className={`truncate ${chosen.length ? 'font-semibold' : ''}`}>{summary}</span>
        <ChevronDown size={14} aria-hidden className="shrink-0" />
      </button>
      <div
        id={id}
        popover="auto"
        role="group"
        aria-label={label}
        className="menu max-h-80 min-w-48 overflow-y-auto rounded-lg border border-line bg-card p-2 text-ink shadow-lg"
      >
        {options.map((value) => (
          <label key={value} className="flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 hover:bg-subtle">
            <input
              type="checkbox"
              checked={chosen.includes(value)}
              onChange={() => onToggle(value)}
              className="size-4 accent-accent"
            />
            {valueLabel(name, value)}
          </label>
        ))}
        {/* A chosen value that the file doesn't have would otherwise be impossible to remove. */}
        {chosen.length > 0 && (
          <button type="button" onClick={onClear} className="mt-1 w-full rounded px-2 py-1.5 text-left underline">
            Clear {label.toLowerCase()}
          </button>
        )}
      </div>
    </>
  )
}
