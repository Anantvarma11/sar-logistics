import { expect, test } from '@playwright/test'
import { signIn } from './helpers'

const person = (role: string) => `${process.env.E2E_USERNAME}-${role}`

test('a salesperson sees their own pages, and the Data Hub explains why it is closed', async ({ page }) => {
  await signIn(page, '/', person('salesperson'))
  await expect(page.getByRole('heading', { name: 'Welcome, Test Salesperson' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'New enquiry' }).first()).toBeVisible()
  await expect(page.getByRole('link', { name: 'Upload data' })).toHaveCount(0)
  await expect(page.getByRole('heading', { name: 'Recent data activity' })).toHaveCount(0)
  await expect(page.getByRole('link', { name: /Corrections to send/ })).toHaveCount(0)

  // The menu is the same for everyone.
  await expect(page.getByRole('navigation', { name: 'Main' }).getByRole('link')).toHaveCount(5)
  await page.getByRole('link', { name: 'Data Hub' }).click()
  await expect(page.getByText("Your account can't open this page")).toBeVisible()
  await expect(page.getByText('It needs permission to see the Data Hub.')).toBeVisible()
  expect((await page.request.get('/api/batches/preview')).status()).not.toBe(200)

  await page.getByRole('link', { name: 'CRM' }).click()
  await expect(page.getByText('You see only the enquiries that you add.')).toBeVisible()
})

test('an analyst has no CRM', async ({ page }) => {
  await signIn(page, '/crm', person('analyst'))
  await expect(page.getByText('It needs permission to see enquiries.')).toBeVisible()
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'CRM snapshot' })).toHaveCount(0)
  await expect(page.getByRole('heading', { name: 'Recent data activity' })).toBeVisible()
  expect((await page.request.get('/api/enquiries')).status()).toBe(403)
})
