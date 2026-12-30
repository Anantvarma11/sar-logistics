import { Monitor, Moon, Sun } from 'lucide-react'
import { Choice } from '@/components/Choice'
import { theme } from '@/lib/theme'

const OPTIONS = [
  { value: 'light', label: 'Light', icon: Sun },
  { value: 'dark', label: 'Dark', icon: Moon },
  { value: 'system', label: 'System', icon: Monitor },
] as const

export function ThemeSwitch() {
  return <Choice label="Theme" value={theme.useValue()} options={OPTIONS} onChange={theme.set} />
}
