import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router'
import { meQuery } from '@/api/auth'

/** The dataset in the address, or the shared SAR dataset. Null when nothing has been loaded yet. */
export function useDatasetId(): string | null {
  const [params] = useSearchParams()
  const { data: user } = useQuery(meQuery)
  return params.get('batch') ?? user?.default_batch_id ?? null
}

/** Change some values in the address and keep the rest. An empty value removes one. */
export function withParams(current: URLSearchParams, changes: Record<string, string | null>): string {
  const next = new URLSearchParams(current)
  for (const [name, value] of Object.entries(changes)) {
    if (value) next.set(name, value)
    else next.delete(name)
  }
  return `?${next}`
}
