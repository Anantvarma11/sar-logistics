import { expect, test } from '@playwright/test'
import { signIn } from './helpers'

test.use({ viewport: { width: 390, height: 844 } })

test('no Data Hub page scrolls sideways on a phone', async ({ page }) => {
  await signIn(page)
  for (const path of ['', '?tab=issues&rule=R02', '?tab=records', '?tab=corrections', '?tab=history', '/upload']) {
    await page.goto(`/data-hub${path}`)
    await expect(page.locator('main table:visible, main input[type=file]').first()).toBeVisible()
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
    expect(overflow, path || 'overview').toBeLessThanOrEqual(0)
  }
})

test('the Dashboard and its job list do not scroll sideways on a phone', async ({ page }) => {
  await signIn(page, '/dashboard')
  const overflow = () => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  await page.getByRole('region', { name: 'Zone ranking' }).waitFor()
  expect(await overflow()).toBeLessThanOrEqual(0)

  await page.getByRole('button', { name: /^Zone:/ }).click()
  const menu = await page.getByRole('group', { name: 'Zone', exact: true }).boundingBox()
  expect(menu!.x).toBeGreaterThanOrEqual(0)
  expect(menu!.x + menu!.width).toBeLessThanOrEqual(390)
  await page.keyboard.press('Escape')

  await page.getByRole('button', { name: 'No salesperson' }).click()
  await expect(page.getByRole('dialog').getByLabel('Total of these jobs')).toBeVisible()
  expect(await page.getByRole('dialog').evaluate((e) => e.scrollWidth - e.clientWidth)).toBeLessThanOrEqual(0)
})
