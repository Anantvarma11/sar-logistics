import { expect, test } from '@playwright/test'
import { lowestContrast, person, sideways, signIn } from './helpers'

test('the organization profile: "Not set", a refused address, a warning and a save', async ({ page }) => {
  await signIn(page, '/settings/organization/profile', person('administrator'))
  await expect(page.getByText('Not set')).toHaveCount(6)
  await page.getByRole('button', { name: 'Edit' }).click()
  await page.getByLabel('Industry (optional)').fill('Freight')
  await page.getByLabel('Website (optional)').fill('example.com')
  await page.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.getByText('Start with https:// or http://')).toBeVisible()
  page.once('dialog', (dialog) => void dialog.dismiss())
  await page.getByRole('link', { name: 'Teams' }).click()
  await expect(page.getByLabel('Industry (optional)')).toHaveValue('Freight') // asked, and stayed
  await page.getByLabel('Website (optional)').fill('')
  await page.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.getByText('Freight')).toBeVisible()
  await expect(page.getByText('Not set')).toHaveCount(5)
  await expect(page.getByText(/by Test Administrator/)).toBeVisible()
})

const PAGES = [
  'organization/profile',
  'organization/business-units',
  'organization/teams',
  'access/projects',
  'access/requests?new=1',
]

test('a reviewer sees all of it and can change none of it', async ({ page }) => {
  await signIn(page, '/settings/organization/profile')
  for (const path of PAGES.slice(0, 4)) {
    await page.goto(`/settings/${path}`)
    await expect(page.getByText('View only')).toBeVisible()
    await expect(page.getByRole('main').getByRole('button', { name: /Add|Edit|Deactivate|Remove|Give/ })).toHaveCount(0)
  }
})

for (const theme of ['light', 'dark']) {
  test(`organization and project pages are readable and fit a phone: ${theme}`, async ({ page }) => {
    await page.addInitScript((theme) => localStorage.setItem('theme', theme), theme)
    await signIn(page, '/', person('administrator'))
    for (const path of PAGES) {
      await page.goto(`/settings/${path}`)
      await page.getByRole('main').getByText('Loading').waitFor({ state: 'detached' })
      await page.waitForLoadState('networkidle')
      const lowest = await lowestContrast(page, 'main')
      expect(lowest.ratio, `${path}: ${lowest.text}`).toBeGreaterThanOrEqual(4.5)
      if (process.env.SCREENSHOTS)
        await page.screenshot({ path: `${process.env.SCREENSHOTS}/e6-${path.replace(/\W+/g, '-')}-${theme}.png` })
      await page.setViewportSize({ width: 390, height: 844 })
      expect(await sideways(page), path).toBeLessThanOrEqual(0)
      await page.setViewportSize({ width: 1440, height: 900 })
    }
  })
}
