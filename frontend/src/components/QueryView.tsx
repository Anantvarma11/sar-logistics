import type { UseQueryResult } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { ErrorMessage, Loading } from './ui'

/** The loading and error states that every page shares. */
export function QueryView<T>({ query, children }: { query: UseQueryResult<T>; children: (data: T) => ReactNode }) {
  if (query.data !== undefined) return children(query.data)
  if (query.error) return <ErrorMessage message={query.error.message} onRetry={() => void query.refetch()} />
  return <Loading />
}
