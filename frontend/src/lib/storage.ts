/** Small choices kept in this browser. Storage can be blocked, and then they last for this visit. */

export function readSaved(key: string): string | null {
  try {
    return localStorage.getItem(key)
  } catch {
    return null
  }
}

export function save(key: string, value: string): void {
  try {
    localStorage.setItem(key, value)
  } catch {
    // Nothing is lost: the choice still applies until the page is closed.
  }
}
