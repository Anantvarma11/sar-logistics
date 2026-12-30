import { expect, test } from 'vitest'
import { loginPath, safeReturnTo } from '@/lib/returnTo'

test('keeps a page inside the app, with its filters', () => {
  expect(safeReturnTo('/dashboard?month=2025-08&zone=North#top')).toBe('/dashboard?month=2025-08&zone=North#top')
})

test.each([
  null,
  '',
  'dashboard',
  'https://evil.example',
  '//evil.example',
  '/\\evil.example',
  '/\t/evil.example',
  '/.//evil.example',
  'javascript:alert(1)',
  '/login?returnTo=/login',
])('sends %j to the home page', (value) => {
  expect(safeReturnTo(value)).toBe('/')
})

test('builds the login address', () => {
  expect(loginPath('/', false)).toBe('/login')
  expect(loginPath('/dashboard?zone=North', true)).toBe('/login?returnTo=%2Fdashboard%3Fzone%3DNorth&ended=1')
})
