import { afterEach, expect, test, vi } from 'vitest'
import { api } from '@/api/client'

afterEach(() => vi.unstubAllGlobals())

/** A server that numbers its answers, and answers only when told to. */
function slowServer() {
  const waiting: (() => void)[] = []
  const fetch = vi.fn(
    () =>
      new Promise<Response>((resolve) => {
        const id = fetch.mock.calls.length
        waiting.push(() => resolve(new Response(JSON.stringify({ id }))))
      }),
  )
  vi.stubGlobal('fetch', fetch)
  return { fetch, answer: () => waiting.splice(0).forEach((go) => go()) }
}
const save = (customer: string) => api<{ id: number }>('/enquiries', { method: 'POST', json: { customer } })

test('a double click sends a change once, and both clicks get its answer', async () => {
  const server = slowServer()
  const clicks = [save('Test Foods'), save('Test Foods')]
  expect(server.fetch).toHaveBeenCalledTimes(1)
  server.answer()
  expect(await Promise.all(clicks)).toEqual([{ id: 1 }, { id: 1 }])
})

test('the same change later, and a different one at once, are sent on their own', async () => {
  const server = slowServer()
  const [first, other] = [save('Test Foods'), save('Demo Motors')]
  expect(server.fetch).toHaveBeenCalledTimes(2)
  server.answer()
  await Promise.all([first, other])
  const again = save('Test Foods')
  expect(server.fetch).toHaveBeenCalledTimes(3)
  server.answer()
  expect(await again).toEqual({ id: 3 })
})

test('after a failure the same change can be tried again', async () => {
  const fetch = vi.fn(() => Promise.resolve(new Response('{}', { status: 500 })))
  vi.stubGlobal('fetch', fetch)
  await expect(save('Test Foods')).rejects.toThrow()
  await expect(save('Test Foods')).rejects.toThrow()
  expect(fetch).toHaveBeenCalledTimes(2)
})
