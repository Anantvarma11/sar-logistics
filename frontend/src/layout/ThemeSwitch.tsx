import { Moon, Sun } from 'lucide-react'
import { setTheme, useTheme } from '@/lib/theme'

export function ThemeSwitch() {
  const theme = useTheme()
  const options = [
    { value: 'light', label: 'Light', icon: Sun },
    { value: 'dark', label: 'Dark', icon: Moon },
  ] as const
  return (
    <div role="group" aria-label="Theme" className="inline-flex rounded-md border border-line p-0.5">
      {options.map(({ value, label, icon: Icon }) => (
        <button
          key={value}
          type="button"
          aria-pressed={theme === value}
          onClick={() => setTheme(value)}
          className="flex items-center gap-1.5 rounded px-2.5 py-1 text-muted aria-pressed:bg-subtle aria-pressed:font-medium aria-pressed:text-ink"
        >
          <Icon size={14} aria-hidden /> {label}
        </button>
      ))}
    </div>
  )
}
