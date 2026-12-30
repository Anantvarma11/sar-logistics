import { expect, test } from '@playwright/test'

test('open a page signed out, sign in, return to it, sign out, and Back shows nothing', async ({ page, context }) => {
  await page.goto('/dashboard?month=2025-08')
  await expect(page).toHaveURL(/\/login\?returnTo=/)
  await expect(page.getByRole('navigation')).toHaveCount(0)

  await page.getByLabel('Username').fill(process.env.E2E_USERNAME!)
  await page.getByLabel('Password', { exact: true }).fill('a wrong password')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('alert')).toHaveText('The username or password is incorrect.')

  await page.getByLabel('Password', { exact: true }).fill(process.env.E2E_PASSWORD!)
  await page.getByLabel('Password', { exact: true }).press('Enter')
  await expect(page).toHaveURL('/dashboard?month=2025-08')
  await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()

  const [cookie] = await context.cookies()
  expect(cookie).toMatchObject({ name: 'sar_session', httpOnly: true, sameSite: 'Lax' })
  expect(await page.evaluate(() => JSON.stringify(localStorage) + document.cookie)).not.toContain(cookie!.value)

  await page.getByRole('link', { name: 'CRM' }).click()
  await page.getByRole('button', { name: 'Test Reviewer' }).click()
  await page.getByRole('button', { name: 'Sign Out' }).click()
  await expect(page).toHaveURL('/login')

  await page.goBack()
  await expect(page).toHaveURL(/\/login/)
  await expect(page.getByRole('navigation')).toHaveCount(0)
  expect((await page.request.get('/api/auth/me')).status()).toBe(401)
})
