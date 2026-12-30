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

const account = {
  username: 'tester',
  display_name: 'Test User',
  roles: [{ id: '1', name: 'Reviewer' }],
  permissions: ['data.view', 'dashboard.view', 'crm.view'],
  is_shared: false,
  must_change_password: false,
  default_batch_id: null,
}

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
    url.endsWith('/login') ? reply(200, account) : signedOut(),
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
  const { client } = open('/dashboard', () => (valid ? reply(200, account) : signedOut()))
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

test('a temporary password has to be changed before anything else is shown', async () => {
  open('/dashboard', (url) => (url.endsWith('/me') ? reply(200, { ...account, must_change_password: true }) : signedOut()))
  expect(await screen.findByRole('heading', { name: 'Choose your own password' })).toBeTruthy()
  expect(screen.queryByRole('navigation')).toBeNull()

  await userEvent.type(screen.getByLabelText('Current password'), 'temporary')
  await userEvent.type(screen.getByLabelText('New password'), 'my-own-password')
  await userEvent.type(screen.getByLabelText('Repeat the new password'), 'something-else')
  await userEvent.click(screen.getByRole('button', { name: 'Change password' }))
  expect(screen.getByRole('alert').textContent).toContain("don't match")
})
