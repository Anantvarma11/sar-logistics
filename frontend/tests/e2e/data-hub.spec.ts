import { readFileSync } from 'node:fs'
import { expect, test } from '@playwright/test'
import { formatChange, formatRupees } from '../../src/lib/format'
import { fixtures, readExpected, signIn } from './helpers'

test('the report shows the bridge, every issue and what was left out', async ({ page }) => {
  const expected = readExpected('expected_workbook.json')
  await signIn(page, '/data-hub')
  await expect(page.getByText('SAR dataset', { exact: true })).toBeVisible()

  const steps = page.getByRole('region', { name: 'Step by step' }).locator('tbody tr')
  await expect(steps).toHaveCount(expected.bridge.length)
  for (const [index, [, revenue, gp]] of expected.bridge.entries()) {
    const format = index === 0 || index === expected.bridge.length - 1 ? formatRupees : formatChange
    await expect(steps.nth(index).locator('td').nth(2)).toHaveText(format(revenue))
    await expect(steps.nth(index).locator('td').nth(3)).toHaveText(format(gp))
  }
  await expect(page.getByText('No job is on hold in this file.')).toBeVisible()
  await expect(page.getByRole('listitem').filter({ hasText: /^Branch/ })).toContainText('Unavailable')
  for (const port of [/^Origin/, /^Destination/])
    await expect(page.getByRole('listitem').filter({ hasText: port })).toContainText('Combined in Tradelane')

  await page.getByRole('link', { name: 'Issues', exact: true }).click()
  for (const [rule, count] of Object.entries(expected.issues as Record<string, number>)) {
    const issue = page.locator('details').filter({ has: page.getByText(rule, { exact: true }) })
    await expect(issue.locator('summary')).toContainText(String(count))
    await issue.locator('summary').click()
    expect(await issue.locator('tbody tr').count()).toBeGreaterThanOrEqual(Math.min(2, count))
  }
  await expect(page.getByText('Unavailable. The file has no invoice date or payment date column.')).toBeVisible()
})

test('records can be filtered to one issue and shown as they were', async ({ page }) => {
  const expected = readExpected('expected_workbook.json')
  await signIn(page, '/data-hub?tab=issues&rule=R02')
  await page.getByRole('link', { name: `See all ${expected.issues.R02} rows in Records` }).click()
  const rows = page.getByRole('region', { name: 'Records' }).locator('tbody tr')
  await expect(rows).toHaveCount(expected.issues.R02)
  await expect(rows.first()).toContainText('₹')
  await page.getByRole('button', { name: 'As in the file' }).click()
  await expect(page.getByRole('columnheader', { name: 'Revenue (INR)' })).toBeVisible()
  await expect(rows.first()).toContainText(/INR|₹|Rs\./)
  await expect(rows.first()).toContainText('R02')
})

test('corrections are listed by zone code and download as a CSV', async ({ page }) => {
  await signIn(page, '/data-hub?tab=corrections')
  await expect(page.getByRole('region', { name: 'Corrections for TSA01' })).toBeVisible()
  const waiting = page.waitForEvent('download')
  await page.getByRole('link', { name: 'Download CSV' }).click()
  const download = await waiting
  expect(download.suggestedFilename()).toBe('corrections.csv')
  const text = readFileSync(await download.path(), 'utf8')
  expect(text).toContain('Zone code,Zone,Job number')
  const shown = await page.getByText(/corrections to make/).textContent()
  expect(text.trim().split('\n').length - 1).toBe(Number.parseInt(shown!.replace(/,/g, ''), 10))
})

test('a CSV with other headings uploads through the mapping screen', async ({ page }) => {
  const expected = readExpected('expected_shipments.json')
  await signIn(page, '/data-hub/upload')
  await page.getByLabel('File').setInputFiles(`${fixtures}/shipments_fixture.csv`)
  await expect(page.getByLabel(/^Revenue/)).toHaveValue('revenue')
  await expect(page.getByLabel('The booking date')).toBeChecked()

  await page.getByLabel(/^Revenue/).selectOption('Not in this file')
  await page.getByLabel('Branch', { exact: true }).selectOption('Not in this file')
  await page.getByRole('button', { name: 'Process this file' }).click()
  await expect(page.getByRole('alert')).toContainText('Map a column to Revenue.')
  await page.getByLabel(/^Revenue/).selectOption('revenue')
  await page.getByRole('button', { name: 'Process this file' }).click()

  await expect(page.getByText('Your file was processed.')).toBeVisible()
  await expect(page.getByText('Your upload', { exact: true })).toBeVisible()
  await expect(page.getByRole('link', { name: String(expected.rows.jobs), exact: true })).toBeVisible()
  await expect(page.getByText(`On hold until a question is answered: ${expected.rows.held}`)).toBeVisible()
  await expect(page.getByText('The amount is in USD, and SAR has given no exchange rate.').first()).toBeVisible()
  await expect(page.getByText('In the file but not used: branch.')).toBeVisible()

  await page.getByRole('link', { name: 'History', exact: true }).click()
  await expect(page.getByRole('region', { name: 'Upload history' }).locator('tbody tr')).toHaveCount(2)
  await page.getByRole('link', { name: 'Open workbook_fixture.xlsx' }).click()
  await expect(page.getByText('SAR dataset', { exact: true })).toBeVisible()
  await page.goto('/data-hub')
  await expect(page.getByText('SAR dataset', { exact: true })).toBeVisible()
})
