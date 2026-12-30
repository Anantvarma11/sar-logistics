import { useSyncExternalStore } from 'react'
import { readSaved, save } from './storage'

/** A choice saved on this device and shown at once everywhere. public/theme.js applies it before the page paints. */
function deviceSetting<T extends string>(key: string, options: readonly T[], fallback: T, apply: (value: T) => void) {
  let value = options.find((option) => option === readSaved(key)) ?? fallback
  const listeners = new Set<() => void>()
  const subscribe = (listener: () => void) => {
    listeners.add(listener)
    return () => listeners.delete(listener)
  }
  return {
    useValue: () => useSyncExternalStore(subscribe, () => value),
    set(next: T) {
      value = next
      save(key, next)
      apply(next)
      listeners.forEach((listener) => listener())
    },
    apply: () => apply(value),
  }
}

const systemTheme = typeof matchMedia === 'function' ? matchMedia('(prefers-color-scheme: dark)') : null

export type Theme = 'light' | 'dark' | 'system'
export const theme = deviceSetting<Theme>('theme', ['light', 'dark', 'system'], 'system', (value) => {
  const isDark = value === 'system' ? systemTheme?.matches : value === 'dark'
  document.documentElement.dataset.theme = isDark ? 'dark' : 'light'
})
// The device can switch between light and dark while the app is open.
systemTheme?.addEventListener('change', theme.apply)

export type Spacing = 'comfortable' | 'compact'
export const tableSpacing = deviceSetting<Spacing>('tables', ['comfortable', 'compact'], 'comfortable', (value) => {
  document.documentElement.dataset.tables = value
})
