import { readFileSync } from 'node:fs'
import { expect, type Browser, type Page } from '@playwright/test'

export const fixtures = '../data/fixtures'
export const readExpected = (name: string) => JSON.parse(readFileSync(`${fixtures}/${name}`, 'utf8'))

export async function signIn(page: Page, path = '/', username = process.env.E2E_USERNAME!) {
  await page.goto(path)
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password', { exact: true }).fill(process.env.E2E_PASSWORD!)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('navigation', { name: 'Main' }).waitFor()
}

/** One of the accounts that belong to one person each, such as "administrator". */
export const person = (role: string) => `${process.env.E2E_USERNAME}-${role}`

export const sideways = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)

/** The lowest WCAG contrast between text and its background inside an element, painted by the browser itself. */
export function lowestContrast(page: Page, selector: string): Promise<{ ratio: number; text: string }> {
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
      for (let e: Element | null = element; e; e = e.parentElement)
        backgrounds.unshift(getComputedStyle(e).backgroundColor)
      const back = paint(backgrounds)
      const front = paint([...backgrounds, getComputedStyle(element).color])
      const ratio = (Math.max(back, front) + 0.05) / (Math.min(back, front) + 0.05)
      if (ratio < lowest.ratio) lowest = { ratio, text: text[0]!.textContent! }
    }
    return lowest
  }, selector)
}

export const OWN_PASSWORD = 'a much better sentence'

/** Adds someone through the page and returns the temporary password it showed. */
export async function addPerson(page: Page, name: string, username: string, role: string) {
  await page.goto('/settings/access/users')
  await page.getByRole('button', { name: 'Add user' }).click()
  const drawer = page.getByRole('dialog', { name: 'Add user' })
  await drawer.getByLabel('Display name').fill(name)
  await drawer.getByLabel('Username').fill(username)
  await drawer.getByRole('checkbox', { name: role }).check()
  await drawer.getByRole('button', { name: 'Add user' }).click()
  const password = await drawer.getByLabel('Temporary password').innerText()
  await drawer.getByRole('button', { name: 'Done' }).click()
  await expect(drawer).toHaveCount(0)
  return password
}

/** Signs in on another device. */
export async function elsewhere(browser: Browser, username: string, password: string) {
  const page = await (await browser.newContext()).newPage()
  await page.goto('/login')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  return page
}

export async function chooseOwnPassword(page: Page, temporary: string) {
  await expect(page.getByRole('heading', { name: 'Choose your own password' })).toBeVisible()
  await page.getByLabel('Current password').fill(temporary)
  await page.getByLabel('New password', { exact: true }).fill(OWN_PASSWORD)
  await page.getByLabel('Repeat the new password').fill(OWN_PASSWORD)
  await page.getByRole('button', { name: 'Change password' }).click()
  await page.getByRole('navigation', { name: 'Main' }).waitFor()
}
