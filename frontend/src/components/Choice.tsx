import type { LucideIcon } from 'lucide-react'

interface ChoiceProps<T extends string> {
  label: string
  value: T
  options: readonly { value: T; label: string; icon?: LucideIcon }[]
  onChange: (value: T) => void
}

/** A few options side by side, where exactly one is on. */
export function Choice<T extends string>({ label, value, options, onChange }: ChoiceProps<T>) {
  return (
    <div role="group" aria-label={label} className="inline-flex rounded-md border border-line p-0.5">
      {options.map(({ value: option, label, icon: Icon }) => (
        <button
          key={option}
          type="button"
          aria-pressed={value === option}
          onClick={() => onChange(option)}
          className="flex items-center gap-1.5 rounded px-2 py-1 text-muted aria-pressed:bg-subtle aria-pressed:font-medium aria-pressed:text-ink"
        >
          {Icon && <Icon size={14} aria-hidden />} {label}
        </button>
      ))}
    </div>
  )
}
