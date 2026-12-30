import { MutationCache, QueryCache, QueryClient } from '@tanstack/react-query'
import { ApiError } from './client'

/**
 * `onSignedOut` runs when any request finds there is no valid session.
 * `hadSession` is false only when the visitor was never signed in during this visit.
 */
export function createQueryClient(onSignedOut: (hadSession: boolean) => void): QueryClient {
  const isSignedOut = (error: Error) => error instanceof ApiError && error.code === 'not_signed_in'

  const client: QueryClient = new QueryClient({
    queryCache: new QueryCache({
      onError: (error) => {
        if (isSignedOut(error)) signOutLocally()
      },
    }),
    mutationCache: new MutationCache({
      onError: (error) => {
        if (isSignedOut(error)) signOutLocally()
      },
    }),
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        retry: (count, error) =>
          count < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
      },
    },
  })

  function signOutLocally() {
    const hadSession = client.getQueryData(['me']) !== undefined
    // Private data must not stay in memory once the session is gone.
    client.clear()
    onSignedOut(hadSession)
  }

  return client
}
