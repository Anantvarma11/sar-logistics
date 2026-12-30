import { chromium, expect, test, type Page } from '@playwright/test'
import { formatDate } from '../../src/lib/format'
import { lowestContrast, signIn } from './helpers'

const account = (number: number) => `${process.env.E2E_USERNAME}-${number}`

/** A date in India, some days from now, as an input expects it. */
const inIndia = (days = 0) =>
  new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' }).format(Date.now() + days * 86_400_000)

async function fill(page: Page, customer: string, followUp: string) {
  const form = page.getByRole('dialog')
  await form.getByLabel('Customer').fill(customer)
  await form.getByLabel('Contact (name, email or phone)').fill('buyer@example.com')
  await form.getByLabel('Origin').fill('Kochi')
  await form.getByLabel('Destination').fill('Hamburg')
  await form.getByLabel('Mode').selectOption('Sea')
  await form.getByLabel('Expected volume').fill('12.5')
  await form.getByLabel('Unit').selectOption('CBM')
  await form.getByLabel('Follow-up date').fill(followUp)
  await form.getByLabel('Owner').fill('Test Owner')
}

async function add(page: Page, customer: string, followUp: string) {
  await page.getByRole('button', { name: 'Add enquiry' }).click()
  await fill(page, customer, followUp)
  await page.getByRole('dialog').getByRole('button', { name: 'Add enquiry' }).click()
  await expect(page.getByRole('dialog')).toBeHidden()
}

const row = (page: Page, customer: string) =>
  page.getByRole('region', { name: 'Enquiries' }).locator('tbody tr').filter({ hasText: customer })
const count = (page: Page, name: string) =>
  page.getByRole('group', { name: /^Follow-ups on/ }).getByRole('button', { name })

test('add an enquiry, edit it, move it to Won, and it leaves the follow-ups', async ({ page }) => {
  await signIn(page, '/crm', account(3))
  await expect(page.getByText('No enquiries yet')).toBeVisible()
  await expect(page.getByText('Enter test details only')).toBeVisible()

  await page.getByRole('button', { name: 'Add enquiry' }).click()
  const form = page.getByRole('dialog')
  await fill(page, '   ', inIndia(-1))
  await expect(form.getByText('This date is in the past, so the enquiry will be listed as overdue.')).toBeVisible()
  await form.getByRole('button', { name: 'Add enquiry' }).click()
  await expect(form.getByText("This can't be empty.")).toBeVisible() // only the server notices this one
  await form.getByLabel('Customer').fill('Example Foods')
  await form.getByRole('button', { name: 'Add enquiry' }).click()
  await expect(page.getByText('Example Foods was added.')).toBeVisible()
  await expect(count(page, 'Overdue')).toContainText('1')
  await expect(row(page, 'Example Foods')).toContainText('12.5 CBM')

  await page.reload()
  await row(page, 'Example Foods').getByRole('button', { name: 'Example Foods', exact: true }).click()
  const drawer = page.getByRole('dialog', { name: 'Example Foods' })
  await drawer.getByRole('button', { name: 'Edit' }).click()
  await drawer.getByLabel('Follow-up date').fill(inIndia())
  await drawer.getByRole('button', { name: 'Save changes' }).click()
  await expect(drawer).toContainText(`${formatDate(inIndia())} Due today`)
  await page.keyboard.press('Escape')
  await expect(drawer).toBeHidden()
  await expect(count(page, 'Due today')).toContainText('1')
  await expect(count(page, 'Overdue')).toContainText('0')

  // Only the allowed moves are offered.
  const buttons = row(page, 'Example Foods').getByRole('button', { name: /^Mark/ })
  await expect(buttons).toHaveText(['Mark as Quoted'])
  await buttons.click()
  await expect(buttons).toHaveText(['Mark as Won', 'Mark as Lost'])
  await buttons.first().click()
  const question = page.getByRole('dialog', { name: 'Mark Example Foods as Won?' })
  await question.getByRole('button', { name: 'Cancel' }).click()
  await expect(row(page, 'Example Foods')).toContainText('Quoted')
  await buttons.first().click()
  await question.getByRole('button', { name: 'Yes, mark as Won' }).click()
  await expect(row(page, 'Example Foods')).toContainText('Closed')
  await expect(count(page, 'Due today')).toContainText('0')

  await row(page, 'Example Foods').getByRole('button', { name: 'Example Foods', exact: true }).click()
  const history = drawer.getByRole('list', { name: 'Stage history' }).getByRole('listitem')
  await expect(history).toHaveText([/^Added as New/, /^New → Quoted/, /^Quoted → Won/])
  await expect(drawer.getByRole('button', { name: 'Edit' })).toHaveCount(0)
})

test('an enquiry is still there after the browser is closed and opened again', async ({ baseURL }, testInfo) => {
  const profile = testInfo.outputPath('browser-profile')
  const open = async () => {
    const context = await chromium.launchPersistentContext(profile, { baseURL })
    return { context, page: await context.newPage() }
  }
  let { context, page } = await open()
  await signIn(page, '/crm', account(4))
  await add(page, 'Example Lamps', inIndia(5))
  await context.close()
  ;({ context, page } = await open())
  await page.goto('/crm') // still signed in
  await expect(row(page, 'Example Lamps')).toContainText(`${formatDate(inIndia(5))} Upcoming`)
  await context.close()
})

test('a move that someone else made first is explained, and changes nothing', async ({ page, browser, baseURL }) => {
  await signIn(page, '/crm', account(5))
  await add(page, 'Example Paper', inIndia(1))
  await row(page, 'Example Paper')
    .getByRole('button', { name: /^Mark as Quoted/ })
    .click()
  await expect(row(page, 'Example Paper')).toContainText('Mark as Lost')
  const other = await (await browser.newContext({ baseURL })).newPage()
  await signIn(other, '/crm', account(5))
  for (const [who, stage] of [
    [other, 'Won'],
    [page, 'Lost'],
  ] as const) {
    await row(who, 'Example Paper')
      .getByRole('button', { name: `Mark as ${stage}: Example Paper` })
      .click()
    await who.getByRole('button', { name: `Yes, mark as ${stage}` }).click()
    if (who === other) await expect(row(other, 'Example Paper')).toContainText('Closed')
  }
  await expect(page.getByRole('alert')).toContainText('already been moved to Won. Nothing was changed.')
  await page.getByRole('button', { name: 'Show the latest' }).click()
  await expect(row(page, 'Example Paper')).toContainText('Won')
  await other.context().close()
})

test('samples fill every list and column, are labelled, and are added once', async ({ page }) => {
  await signIn(page, '/crm', account(6))
  await page.getByRole('button', { name: 'Add sample enquiries' }).click()
  const rows = page.getByRole('region', { name: 'Enquiries' }).locator('tbody tr')
  await expect(rows).toHaveCount(7)
  await expect(rows.getByText('Sample', { exact: true })).toHaveCount(7)
  await expect(page.getByRole('button', { name: 'Add sample enquiries' })).toHaveCount(0)

  for (const [name, wanted] of [
    ['Overdue', 2],
    ['Due today', 1],
    ['Upcoming', 2],
  ] as const) {
    await count(page, name).click()
    await expect(rows).toHaveCount(wanted)
    await expect(count(page, name)).toContainText(String(wanted))
    for (const text of await rows.allInnerTexts()) expect(text).toContain(name)
  }
  await page.getByRole('button', { name: 'Show all' }).click()
  await page.getByRole('button', { name: 'Pipeline' }).click()
  for (const [stage, wanted] of [
    ['New', 3],
    ['Quoted', 2],
    ['Won', 1],
    ['Lost', 1],
  ] as const)
    await expect(page.getByRole('region', { name: stage, exact: true }).getByRole('listitem')).toHaveCount(wanted)
  await page.reload()
  await expect(page.getByRole('region', { name: 'Won', exact: true })).toBeVisible()
})

for (const theme of ['light', 'dark']) {
  test(`CRM and Home are readable and fit a phone: ${theme}`, async ({ page }) => {
    await page.addInitScript((theme) => localStorage.setItem('theme', theme), theme)
    await signIn(page, '/crm', account(theme === 'light' ? 7 : 8))
    await page.getByRole('button', { name: 'Add sample enquiries' }).click()
    await expect(page.getByRole('region', { name: 'Enquiries' })).toBeVisible()
    const check = async (name: string, selector = 'main') => {
      const lowest = await lowestContrast(page, selector)
      expect(lowest.ratio, `${name}: ${lowest.text}`).toBeGreaterThanOrEqual(4.5)
      for (const width of [390, 1440]) {
        await page.setViewportSize({ width, height: 844 })
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
        expect(overflow, `${name} at ${width}`).toBeLessThanOrEqual(0)
      }
    }
    await check('list')
    await page.getByRole('button', { name: 'Pipeline' }).click()
    await expect(page.getByRole('region', { name: 'Lost', exact: true })).toBeVisible()
    await check('pipeline')
    await page.getByRole('button', { name: 'Sample Spices', exact: true }).click()
    await expect(page.getByRole('list', { name: 'Stage history' })).toBeVisible()
    await check('details', 'dialog')
    await page.getByRole('button', { name: 'Edit' }).click()
    await check('form', 'dialog')
    await page.goto('/')
    await expect(page.getByText('Overdue follow-ups')).toBeVisible()
    await check('home')
  })
}
