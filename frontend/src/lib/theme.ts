import { useSyncExternalStore } from 'react'

export type Theme = 'light' | 'dark'

const CHANGED = 'themechange'

function currentTheme(): Theme {
  return document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light'
}

export function setTheme(theme: Theme): void {
  document.documentElement.dataset.theme = theme
  try {
    localStorage.setItem('theme', theme)
  } catch {
    // Storage can be blocked. The theme still changes for this visit.
  }
  window.dispatchEvent(new Event(CHANGED))
}

export function useTheme(): Theme {
  return useSyncExternalStore((notify) => {
    window.addEventListener(CHANGED, notify)
    return () => window.removeEventListener(CHANGED, notify)
  }, currentTheme)
}
