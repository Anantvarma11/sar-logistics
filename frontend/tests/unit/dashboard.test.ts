import { expect, test } from 'vitest'
import { clearFilters, readSelection, toggleValue, valueLabel } from '@/features/dashboard/selection'
import { formatAxis, formatPercent, formatPoints } from '@/lib/format'

const params = (text: string) => new URLSearchParams(text)

test('filters are read from the address, and everything else there is left alone', () => {
  expect(readSelection(params('batch=7&month=2025-08&month=2025-09&zone=East&other=1'))).toEqual({
    month: ['2025-08', '2025-09'],
    zone: ['East'],
  })
  expect(readSelection(params('batch=7'))).toEqual({})
})

test('choosing a value adds it, and choosing it again removes it', () => {
  const one = toggleValue(params('batch=7&zone=East'), 'zone', 'West')
  expect(one.getAll('zone')).toEqual(['East', 'West'])
  expect(toggleValue(one, 'zone', 'East').getAll('zone')).toEqual(['West'])
  expect(toggleValue(params('batch=7&zone=East'), 'zone', 'East').toString()).toBe('batch=7')
})

test('clearing filters keeps the dataset', () => {
  const all = params('batch=7&month=2025-08&zone=East')
  expect(clearFilters(all).toString()).toBe('batch=7')
  expect(clearFilters(all, ['zone']).toString()).toBe('batch=7&month=2025-08')
})

test('blank values and months have readable names', () => {
  expect(valueLabel('salesperson', '__unassigned__')).toBe('Unassigned')
  expect(valueLabel('month', '__none__')).toBe('No date')
  expect(valueLabel('branch', '__none__')).toBe('No branch')
  expect(valueLabel('month', '2025-08')).toBe('Aug 2025')
})

test('a percentage that has no answer is not shown as zero', () => {
  expect(formatPercent(null)).toBe('Not available')
  expect(formatPercent(0)).toBe('0.00%')
  expect(formatPercent(-1.5)).toBe('−1.50%')
  expect(formatPoints(1.25)).toBe('+1.25 pts')
  expect(formatPoints(-0.4)).toBe('−0.40 pts')
})

test.each([
  [0, '₹0'],
  [1_500_000_000, '₹1.5 Cr'],
  [20_000_000_000, '₹20 Cr'],
  [50_000_000, '₹5 L'],
  [1_000_000, '₹10,000'],
  [-1_500_000_000, '−₹1.5 Cr'],
])('axis label for %d paise', (paise, text) => expect(formatAxis(paise)).toBe(text))
