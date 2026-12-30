import { expect, test } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { person, sideways, signIn } from './helpers'

const rules: { code: string; title: string }[] = JSON.parse(readFileSync('src/features/help/rules.json', 'utf8'))
const NOTE = '<img src=x onerror="document.title=1"> <b>bold?</b>\nSecond line'

test('one support request from both sides, with HTML shown as plain text', async ({ page, browser }) => {
  await signIn(page, '/crm?view=overdue', person('salesperson'))
  await page.getByRole('button', { name: 'Test Salesperson' }).click()
  await page.locator('#profile').getByRole('link', { name: 'Support' }).click()
  await expect(page.getByText('No email is sent and no outside help desk is connected.')).toBeVisible()
  await page.getByRole('button', { name: 'New request' }).click()
  const form = page.getByRole('dialog', { name: 'New support request' })
  await form.getByLabel('What is it about?').selectOption('Problem')
  await form.getByLabel('Subject').fill('A follow-up looks wrong')
  await form.getByLabel('Description').fill(NOTE)
  await form.getByRole('checkbox', { name: /Attach the page I came from: \/crm/ }).check()
  await form.getByRole('button', { name: 'Send request' }).click()
  const mine = page.getByRole('dialog', { name: 'A follow-up looks wrong' })
  await expect(mine.getByRole('list', { name: 'Messages' })).toContainText('<b>bold?</b>')
  await expect(mine.locator('img, b')).toHaveCount(0)
  await expect(mine.getByRole('link', { name: '/crm' })).toBeVisible()
  await expect(mine.getByRole('button', { name: 'Start work' })).toHaveCount(0)

  const office = await (await browser.newContext()).newPage()
  await signIn(office, '/settings/support', person('administrator'))
  await office.getByRole('button', { name: 'A follow-up looks wrong' }).click()
  const theirs = office.getByRole('dialog', { name: 'A follow-up looks wrong' })
  await expect(theirs).toContainText('Test Salesperson')
  await theirs.getByRole('button', { name: 'Start work' }).click()
  await theirs.getByLabel('Your message').fill('Fixed the date. Please look again.')
  await theirs.getByRole('button', { name: 'Send message' }).click()
  await expect(theirs.getByRole('list', { name: 'Messages' })).toContainText('Fixed the date.')
  await theirs.getByRole('button', { name: 'Mark as resolved' }).click()
  await expect(theirs.getByLabel('What is still wrong?')).toBeVisible()

  await page.reload()
  await expect(mine).toContainText('Handled by')
  await expect(mine).toContainText('Fixed the date.')
  await mine.getByLabel('What is still wrong?').fill('It came back.')
  await mine.getByRole('button', { name: 'Open again' }).click()
  await expect(mine.getByLabel('Your message')).toBeVisible()
  await mine.getByRole('button', { name: 'Close' }).click()
  await expect(page.getByRole('link', { name: 'Open (1)' })).toHaveAttribute('aria-current', 'page')

  const stranger = await (await browser.newContext()).newPage()
  await signIn(stranger, '/settings/support', person('analyst'))
  await expect(stranger.getByText('No requests are Open')).toBeVisible()
})

test('all five profile menu items work', async ({ page }) => {
  await signIn(page, '/dashboard')
  const open = async () => {
    await page.getByRole('button', { name: 'Test Reviewer' }).click()
    return page.locator('#profile')
  }
  await (await open()).getByRole('link', { name: 'My Profile' }).click()
  await expect(page.getByRole('heading', { name: 'My Profile', level: 1 })).toBeVisible()
  await (await open()).getByRole('link', { name: 'Help' }).click()
  await expect(page.getByRole('heading', { name: 'Help Center', level: 1 })).toBeVisible()
  await (await open()).getByRole('link', { name: 'Support' }).click()
  await expect(page.getByRole('heading', { name: 'Support', level: 1 })).toBeVisible()
  await page.getByRole('button', { name: 'New request' }).click()
  const form = page.getByRole('dialog', { name: 'New support request' })
  await expect(form.getByText('This account is shared, so everyone who uses it sees this request.')).toBeVisible()
  await form.getByRole('button', { name: 'Cancel' }).click()
  await (await open()).getByRole('button', { name: 'Dark' }).click()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await page.locator('#profile').getByRole('button', { name: 'Sign Out' }).click()
  await expect(page).toHaveURL('/login')
})

test('every guide opens its page, search finds rules, and closed steps are marked', async ({ page }) => {
  await signIn(page, '/settings/help', person('salesperson'))
  const guides = page.getByRole('list', { name: 'Guides' }).getByRole('link')
  await expect(guides).toHaveCount(8)
  const titles = await guides.allInnerTexts()
  for (const title of titles) {
    await page.goto('/settings/help')
    await guides.getByText(title, { exact: true }).click()
    await expect(page.getByRole('heading', { name: title, level: 2 })).toBeVisible()
    await page.setViewportSize({ width: 390, height: 844 })
    expect(await sideways(page), title).toBeLessThanOrEqual(0)
    await page.setViewportSize({ width: 1440, height: 900 })
    const link = page.getByRole('main').getByRole('link', { name: /^Open / })
    const target = (await link.getAttribute('href'))!
    await link.click()
    await expect(page).toHaveURL(target)
    await expect(page.getByText('Page not found')).toHaveCount(0)
    await expect(page.getByRole('main')).not.toBeEmpty()
  }

  await page.goto('/settings/help?guide=data-hub')
  await expect(page.getByText("Your account can't do this").first()).toBeVisible()
  const shown = page.locator('dl[aria-label=Rules] > div')
  await expect(shown).toHaveCount(16)
  for (const [index, { code, title }] of rules.entries())
    await expect(shown.nth(index)).toContainText(`${code} ${title}`)

  await page.goto('/settings/help')
  await page.getByLabel('Search the guides').fill('r07')
  await expect(guides).toHaveText(['Using the Data Hub'])
  await page.getByLabel('Search the guides').fill('zebra')
  await expect(page.getByText('No guide matches')).toBeVisible()
})
