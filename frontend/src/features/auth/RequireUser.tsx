import { useQuery } from '@tanstack/react-query'
import { Outlet } from 'react-router'
import { meQuery } from '@/api/auth'
import { ApiError } from '@/api/client'
import { Card, ErrorMessage, Loading } from '@/components/ui'
import { ChangePasswordForm } from './ChangePasswordForm'

/**
 * Guards every page except login. This is a convenience for the visitor: the API does the real
 * protecting. A signed-out answer is handled in queryClient.ts, which sends the visitor to login.
 */
export function RequireUser() {
  const { data, error, refetch } = useQuery(meQuery)
  if (data?.must_change_password) return <FirstPassword name={data.display_name} />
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

/** Shown in place of every page until a temporary password has been replaced. */
function FirstPassword({ name }: { name: string }) {
  return (
    <main className="grid min-h-dvh place-items-center p-4">
      <Card className="w-full max-w-md p-7">
        <h1 className="text-xl font-semibold">Choose your own password</h1>
        <p className="mt-1 mb-5 text-muted">
          Welcome, {name}. You signed in with a temporary password, which has to be replaced first.
        </p>
        <ChangePasswordForm />
      </Card>
    </main>
  )
}
