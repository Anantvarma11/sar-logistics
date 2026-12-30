import { expect, test } from '@playwright/test'
import { lowestContrast, signIn } from './helpers'

for (const theme of ['light', 'dark']) {
  for (const [size, width] of [['desktop', 1440], ['phone', 390]] as const) {
    test(`the sidebar and profile menu are readable: ${theme}, ${size}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 844 })
      await page.addInitScript((theme) => localStorage.setItem('theme', theme), theme)
      await signIn(page, '/settings')
      const bar = page.getByRole('navigation', { name: 'Main' }).locator('..')
      const side = await bar.evaluate((e) => getComputedStyle(e).backgroundColor)
      expect(side).toBe(theme === 'light' ? 'rgb(238, 241, 244)' : 'rgb(9, 19, 33)')

      const active = page.getByRole('link', { name: 'Settings' })
      const other = page.getByRole('link', { name: 'CRM' })
      const back = (link: typeof active) => link.evaluate((e) => getComputedStyle(e).backgroundColor)
      const [activeBack, restBack] = [await back(active), await back(other)]
      expect(activeBack).not.toBe(restBack)
      await other.hover()
      expect(await back(other)).not.toBe(restBack)
      expect((await lowestContrast(page, 'nav[aria-label=Main]')).ratio).toBeGreaterThanOrEqual(4.5)

      await page.keyboard.press('Tab')
      await page.keyboard.press('Tab')
      const outline = await page.evaluate(() => getComputedStyle(document.activeElement!).outlineStyle)
      expect(outline).toBe('solid')

      await page.getByRole('button', { name: 'Test Reviewer' }).click()
      await expect(page.locator('#profile')).toBeVisible()
      const lowest = await lowestContrast(page, '#profile')
      expect(lowest.ratio, lowest.text).toBeGreaterThanOrEqual(4.5)
      if (process.env.SCREENSHOTS) await page.screenshot({ path: `${process.env.SCREENSHOTS}/side-${theme}-${size}.png` })
    })
  }
}
