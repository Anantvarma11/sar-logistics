import { expect, test, type Page } from '@playwright/test'
import { signIn } from './helpers'

/** The lowest WCAG contrast between text and its background inside an element, painted by the browser itself. */
function lowestContrast(page: Page, selector: string): Promise<{ ratio: number; text: string }> {
  return page.evaluate((selector) => {
    const context = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d')!
    // Painting every ancestor's background in order handles see-through colours.
    const paint = (colours: string[]) => {
      context.clearRect(0, 0, 1, 1)
      for (const colour of colours) {
        context.fillStyle = colour
        context.fillRect(0, 0, 1, 1)
      }
      const [r, g, b] = [...context.getImageData(0, 0, 1, 1).data].map((value) => {
        const part = value / 255
        return part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4
      })
      return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!
    }
    let lowest = { ratio: 99, text: '' }
    const root = document.querySelector(selector)!
    for (const element of [root, ...root.querySelectorAll('*')]) {
      const text = [...element.childNodes].filter((n) => n.nodeType === 3 && n.textContent?.trim())
      if (!text.length || !element.checkVisibility()) continue
      const backgrounds: string[] = []
      for (let e: Element | null = element; e; e = e.parentElement) backgrounds.unshift(getComputedStyle(e).backgroundColor)
      const back = paint(backgrounds)
      const front = paint([...backgrounds, getComputedStyle(element).color])
      const ratio = (Math.max(back, front) + 0.05) / (Math.min(back, front) + 0.05)
      if (ratio < lowest.ratio) lowest = { ratio, text: text[0]!.textContent! }
    }
    return lowest
  }, selector)
}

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
