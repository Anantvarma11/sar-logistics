import { expect, test, type Page } from '@playwright/test'
import { signIn } from './helpers'

const account = `${process.env.E2E_USERNAME}-9`
const card = (page: Page, name: string) =>
  page.locator('main section').filter({ has: page.getByRole('heading', { name, exact: true, level: 2 }) })
const attention = (page: Page) => card(page, 'Needs attention')
const total = (page: Page) => page.getByRole('dialog').getByLabel('Total of these jobs')

/**
 * For each line: something on the page it opens that shows how many records are there.
 * This file has no jobs on hold. That line is checked with another file in backend/tests/test_home.py.
 */
const LANDS: Record<string, (page: Page, count: string) => Promise<void>> = {
  'Overdue follow-ups': (page, count) =>
    expect(page.getByRole('region', { name: 'Enquiries' }).locator('tbody tr')).toHaveCount(Number(count)),
  'Follow-ups due today': (page, count) =>
    expect(page.getByRole('region', { name: 'Enquiries' }).locator('tbody tr')).toHaveCount(Number(count)),
  'Jobs with a negative margin': (page, count) => expect(total(page)).toContainText(`Jobs${count}`),
  'Jobs with no salesperson': (page, count) => expect(total(page)).toContainText(`Jobs${count}`),
  'Jobs with no customer': (page, count) => expect(total(page)).toContainText(`Jobs${count}`),
  'Corrections to send to branches': (page, count) =>
    expect(page.getByText(`${count} corrections to make`)).toBeVisible(),
}

test('Home says what needs doing, and every line opens a page with the same count', async ({ page }) => {
  await signIn(page, '/', account)
  await expect(page.getByRole('heading', { name: 'Welcome, Test Reviewer' })).toBeVisible()
  await expect(card(page, 'CRM snapshot')).toContainText('No enquiries yet')
  await expect(attention(page)).toContainText(
    "Can't be checked: unpaid for more than 60 days (no invoice date or payment date column), delivered with no invoice",
  )
  await page.goto('/crm')
  await page.getByRole('button', { name: 'Add sample enquiries' }).click()
  await expect(page.getByText('7 samples added.')).toBeVisible()
  await page.getByRole('link', { name: 'Home' }).click()
  await expect(card(page, 'CRM snapshot')).toContainText('Includes 7 sample enquiries.')

  const lines = attention(page).getByRole('listitem').getByRole('link')
  await expect(attention(page).getByRole('link', { name: /^Overdue follow-ups/ })).toBeVisible()
  const kinds = new Set<string>()
  for (let index = 0; index < (await lines.count()); index++) {
    const line = lines.nth(index)
    const [label, count] = (await line.locator('> span').allInnerTexts()) as [string, string]
    await line.click()
    const rule = /^(R\d\d) /.exec(label)?.[1]
    if (rule) {
      const opened = page.locator('details[open] > summary')
      await expect(opened).toContainText(rule)
      await expect(opened).toContainText(new RegExp(`${count}$`))
      await expect(opened).toBeInViewport()
    } else {
      await LANDS[label]!(page, count)
    }
    kinds.add(rule ? 'question' : label)
    await page.goto('/')
    await expect(lines.first()).toBeVisible()
  }
  expect(kinds).toEqual(new Set([...Object.keys(LANDS), 'question']))
})

test('key figures match the Dashboard, and show the exact amount on keyboard focus', async ({ page }) => {
  await signIn(page, '/', account)
  const figure = page.getByRole('list', { name: 'Key figures' }).getByRole('listitem')
  await expect(figure).toHaveCount(5)
  const exact = figure.filter({ hasText: 'Revenue' }).getByRole('tooltip', { includeHidden: true })
  await expect(exact.first()).toBeHidden()
  await figure.first().getByRole('link').focus()
  await page.keyboard.press('Shift+Tab')
  await page.keyboard.press('Tab')
  await expect(exact.first()).toBeVisible()
  const amount = (await exact.first().innerText()).replace('Exactly ', '')
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL('/dashboard')
  await expect(page.locator('main dl')).toContainText(amount)
  await page.goBack()
  await figure.filter({ hasText: 'Total shipments' }).click()
  await expect(page).toHaveURL('/data-hub')
})

test('quick actions work from Home and by direct link', async ({ page }) => {
  await signIn(page, '/crm?new=1', account)
  await expect(page.getByRole('dialog', { name: 'Add enquiry' })).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page).toHaveURL('/crm')
  await page.goto('/')
  await page.getByRole('link', { name: 'New enquiry' }).click()
  await expect(page.getByRole('dialog', { name: 'Add enquiry' })).toBeVisible()
  await page.goto('/')
  await page.getByRole('link', { name: 'Upload data' }).click()
  await expect(page.getByLabel('File')).toBeVisible()
})

test('one section can fail while the others work, and Retry brings it back', async ({ page }) => {
  await page.route('**/api/home', async (route) => {
    const response = await route.fetch()
    const home = await response.json()
    await route.fulfill({ response, json: { ...home, overview: { status: 'error', data: null } } })
  })
  await signIn(page, '/', account)
  await expect(card(page, 'Business overview').getByRole('alert')).toContainText("This part couldn't be loaded.")
  await expect(page.getByRole('list', { name: 'Key figures' })).toContainText('Revenue')
  await expect(attention(page).getByRole('link').first()).toBeVisible()
  await page.unroute('**/api/home')
  await card(page, 'Business overview').getByRole('button', { name: 'Retry' }).click()
  await expect(page.getByRole('region', { name: 'Top zones' })).toBeVisible()
})

for (const theme of ['light', 'dark']) {
  test(`the layout fits each screen: ${theme}`, async ({ page }) => {
    await page.addInitScript((theme) => localStorage.setItem('theme', theme), theme)
    await signIn(page, '/', account)
    const [left, right] = [attention(page), card(page, 'CRM snapshot')]
    for (const [width, height] of [[1440, 900], [1024, 768], [390, 844]] as const) {
      await page.setViewportSize({ width, height })
      await expect(page.getByRole('region', { name: 'Top zones' })).toBeVisible()
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
      expect(overflow, String(width)).toBeLessThanOrEqual(0)
      if (process.env.SCREENSHOTS)
        await page.screenshot({ path: `${process.env.SCREENSHOTS}/home-${theme}-${width}.png`, fullPage: true })
      const [a, b] = [(await left.boundingBox())!, (await right.boundingBox())!]
      if (width === 390) expect(b.y).toBeGreaterThan(a.y + a.height)
      else expect(b.y).toBe(a.y)
      if (width === 1440) expect(Math.max(a.y + a.height, b.y + b.height)).toBeLessThanOrEqual(900)
      // A card with a short list may not stay as tall as a long one beside it.
      for (const name of ['Business overview', 'Recent data activity']) {
        const empty = await card(page, name).evaluate(
          (e) => e.getBoundingClientRect().bottom - e.lastElementChild!.getBoundingClientRect().bottom,
        )
        expect(empty, `empty space in "${name}" at ${width}`).toBeLessThan(40)
      }
    }
  })
}
