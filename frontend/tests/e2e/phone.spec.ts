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
