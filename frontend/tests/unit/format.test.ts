import { expect, test } from 'vitest'
import { formatAmount, formatChange, formatDate, formatRupees, formatShort, formatTime } from '@/lib/format'
import { withParams } from '@/features/dataset/useDataset'

test.each([
  [1234567890, '₹1,23,45,678.90', '₹1.23 Cr'],
  [12345678, '₹1,23,456.78', '₹1.23 L'],
  [100005, '₹1,000.05', '₹1,000.05'],
  [0, '₹0.00', '₹0.00'],
  [-50, '−₹0.50', '−₹0.50'],
  [-1234567890, '−₹1,23,45,678.90', '−₹1.23 Cr'],
])('%d paise', (paise, exact, short) => {
  expect(formatRupees(paise)).toBe(exact)
  expect(formatShort(paise)).toBe(short)
})

test('changes show their direction', () => {
  expect(formatChange(100)).toBe('+₹1.00')
  expect(formatChange(-100)).toBe('−₹1.00')
  expect(formatChange(0)).toBe('₹0.00')
})

test('other currencies are never shown as rupees', () => {
  expect(formatAmount(12345678, 'USD')).toBe('USD 123,456.78')
  expect(formatAmount(100, null)).toBe('1.00 (currency not given)')
  expect(formatAmount(100, 'INR')).toBe('₹1.00')
})

test('dates stay on their own day, and times are in India', () => {
  expect(formatDate('2026-01-08')).toBe('8 Jan 2026')
  expect(formatDate('2025-09-20')).toBe('20 Sep 2025')
  expect(formatTime('2026-01-08T19:00:00Z')).toBe('9 Jan 2026, 00:30')
})

test('changing the address keeps the other choices', () => {
  const params = new URLSearchParams('batch=1&rule=R05')
  expect(withParams(params, { rule: null, tab: 'records' })).toBe('?batch=1&tab=records')
})
