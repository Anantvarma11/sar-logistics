import { QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, expect, test, vi } from 'vitest'
import { createQueryClient } from '@/api/queryClient'
import { loginPath } from '@/lib/returnTo'
import { routes } from '@/routes'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function reply(status: number, body?: unknown) {
  return Promise.resolve(new Response(body ? JSON.stringify(body) : null, { status }))
}
const signedOut = () => reply(401, { error: { code: 'not_signed_in', message: 'Please sign in.' } })

function open(path: string, answer: (url: string) => Promise<Response>) {
  vi.stubGlobal('fetch', vi.fn(answer))
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  const client = createQueryClient((hadSession) => {
    const { pathname, search } = router.state.location
    if (pathname !== '/login') void router.navigate(loginPath(pathname + search, hadSession), { replace: true })
  })
  render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return { router, client }
}

test('shows nothing private while the session is being checked', () => {
  open('/dashboard', () => new Promise(() => {}))
  expect(screen.getByRole('status').textContent).toContain('Loading')
  expect(screen.queryByRole('navigation')).toBeNull()
})

test('a signed-out visitor signs in and returns to the page they asked for', async () => {
  const user = userEvent.setup()
  const { router } = open('/dashboard?zone=North', (url) =>
    url.endsWith('/login') ? reply(200, { display_name: 'Test User', default_batch_id: null }) : signedOut(),
  )
  await user.type(await screen.findByLabelText('Username'), 'tester')
  expect(screen.queryByText('Your session has ended')).toBeNull()
  await user.type(screen.getByLabelText('Password'), 'anything{Enter}')
  await screen.findByRole('heading', { name: 'Dashboard' })
  expect(router.state.location.search).toBe('?zone=North')
})

test('a wrong login shows the message and stays on the page', async () => {
  const user = userEvent.setup()
  open('/login', () => reply(401, { error: { code: 'invalid_login', message: 'The username or password is incorrect.' } }))
  await user.type(screen.getByLabelText('Username'), 'tester')
  await user.type(screen.getByLabelText('Password'), 'wrong{Enter}')
  expect((await screen.findByRole('alert')).textContent).toBe('The username or password is incorrect.')
})

test('an ended session clears cached data and explains why', async () => {
  let valid = true
  const { client } = open('/dashboard', () => (valid ? reply(200, { display_name: 'Test User', default_batch_id: null }) : signedOut()))
  await screen.findByRole('heading', { name: 'Dashboard' })
  client.setQueryData(['private'], 'figures')
  valid = false
  await client.refetchQueries({ queryKey: ['me'] })
  await screen.findByText('Your session has ended')
  expect(client.getQueryData(['private'])).toBeUndefined()
  expect(client.getQueryData(['me'])).toBeUndefined()
})

test('a server failure is not treated as signed out', async () => {
  const { router } = open('/dashboard', () => reply(400, { error: { code: 'x', message: 'Try later.' } }))
  await waitFor(() => expect(screen.getByRole('alert').textContent).toContain('Try later.'))
  expect(router.state.location.pathname).toBe('/dashboard')
})
