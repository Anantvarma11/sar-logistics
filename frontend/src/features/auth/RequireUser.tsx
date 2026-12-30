import { useQuery } from '@tanstack/react-query'
import { Outlet } from 'react-router'
import { meQuery } from '@/api/auth'
import { ApiError } from '@/api/client'
import { ErrorMessage, Loading } from '@/components/ui'

/**
 * Guards every page except login. This is a convenience for the visitor: the API does the real
 * protecting. A signed-out answer is handled in queryClient.ts, which sends the visitor to login.
 */
export function RequireUser() {
  const { data, error, refetch } = useQuery(meQuery)
  if (data) return <Outlet />
  if (error && !(error instanceof ApiError && error.status === 401)) {
    return (
      <main className="mx-auto max-w-lg p-6">
        <ErrorMessage message={error.message} onRetry={() => void refetch()} />
      </main>
    )
  }
  return <Loading />
}
