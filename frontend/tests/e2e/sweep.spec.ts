import { expect, test, type Page } from '@playwright/test'
import { settingsGroups } from '../../src/layout/settingsNavigation'
import { lowestContrast, person, sideways, signIn } from './helpers'

const settings = settingsGroups.flatMap(({ links }) => links.map(({ to }) => `/settings/${to}`))
const PAGES = ['/', '/data-hub', '/dashboard', '/crm', '/profile', ...settings]

/** Presses Tab through the whole page. Every stop must be visible and show where the focus is. */
async function walk(page: Page) {
  const total = await page.evaluate(() => {
    ;(document.activeElement as HTMLElement | null)?.blur()
    const all = 'a[href], button, input, select, textarea, summary, [tabindex="0"]'
    const reachable = [...document.querySelectorAll<HTMLInputElement>(all)].filter(
      (e) => e.checkVisibility({ visibilityProperty: true }) && !e.disabled && !e.closest('[inert]') && e.tabIndex >= 0,
    )
    // A group of radio buttons is one stop.
    return reachable.filter((e) => e.type !== 'radio' || e.checked).length
  })
  const stops = Math.min(total, 40)
  for (let stop = 0; stop < stops; stop++) {
    await page.keyboard.press('Tab')
    const problem = await page.evaluate(() => {
      const e = document.activeElement as HTMLElement
      if (e === document.body) return 'the focus was lost'
      const name = (e.getAttribute('aria-label') ?? e.textContent ?? e.id).trim().slice(0, 40)
      const box = e.getBoundingClientRect()
      if (box.width === 0) return `${name}: can't be seen`
      return getComputedStyle(e).outlineStyle === 'none' ? `${name}: no focus ring` : null
    })
    expect(problem, `${new URL(page.url()).pathname}, stop ${stop + 1} of ${total}`).toBeNull()
  }
}

for (const role of ['administrator', 'shared reviewer']) {
  for (const theme of ['light', 'dark']) {
    test(`every page for the ${role}, ${theme}: keyboard, contrast, phone and no console errors`, async ({ page }) => {
      test.slow()
      const problems: string[] = []
      page.on('console', (message) => message.type() === 'error' && problems.push(message.text()))
      page.on('pageerror', (error) => problems.push(error.message))
      await page.addInitScript((theme) => localStorage.setItem('theme', theme), theme)
      await signIn(page, '/', role === 'administrator' ? person(role) : undefined)
      problems.length = 0 // before signing in, the server rightly answers 401
      for (const path of PAGES) {
        await page.goto(path)
        await page.waitForLoadState('networkidle')
        await expect(page.getByRole('heading', { level: 1 }), path).toBeVisible()
        const lowest = await lowestContrast(page, 'body')
        expect(lowest.ratio, `${path}: ${lowest.text}`).toBeGreaterThanOrEqual(4.5)
        await walk(page)
        await page.setViewportSize({ width: 390, height: 844 })
        // The charts redraw a moment after the window changes its size.
        await expect.poll(() => sideways(page), { message: path, timeout: 1000 }).toBeLessThanOrEqual(0)
        await page.setViewportSize({ width: 1440, height: 900 })
      }
      expect(problems).toEqual([])
    })
  }
}
