import { readFileSync } from 'node:fs'
import { expect, test } from '@playwright/test'
import { addPerson, chooseOwnPassword, elsewhere, lowestContrast, person, sideways, signIn } from './helpers'

test('an access review from start to report', async ({ page }) => {
  await signIn(page, '/', person('administrator'))
  await addPerson(page, 'Moved Away', 'moved.away', 'Manager')
  await page.goto('/settings/security/reviews')
  await page.getByRole('button', { name: 'New review' }).click()
  const form = page.getByRole('dialog', { name: 'New review' })
  await form.getByLabel('Name').fill('Managers at year end')
  await form.getByLabel('What to review').selectOption('role')
  await form.getByLabel('Role', { exact: true }).selectOption('Manager')
  await form.getByRole('button', { name: 'Start review' }).click()

  await expect(page.getByText('0 of 2 decided')).toBeVisible()
  const complete = page.getByRole('button', { name: 'Complete review' })
  await expect(complete).toBeDisabled()
  await page.getByRole('button', { name: 'Keep: Test Manager, Manager' }).click()
  await expect(page.getByText('1 of 2 decided')).toBeVisible()
  await page.getByRole('button', { name: 'Remove: Moved Away, Manager' }).click()
  await page.getByLabel('Why should it go?').fill('=Works in another office')
  await page.getByRole('button', { name: 'Mark for removal' }).click()
  await expect(page.getByText('2 of 2 decided')).toBeVisible()

  await complete.click()
  const question = page.getByRole('group', { name: 'Complete this review' })
  await expect(question.getByRole('listitem')).toHaveText(['Removed: Moved Away, Manager role. '])
  await question.getByRole('button', { name: 'Yes, complete this review' }).click()
  await expect(page.getByRole('cell', { name: 'Removed', exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: /Keep|Remove|Complete/ })).toHaveCount(0)
  const download = page.waitForEvent('download')
  await page.getByRole('link', { name: 'Download CSV' }).click()
  const report = readFileSync(await (await download).path(), 'utf8')
  expect(report).toContain("'=Works in another office")

  await page.goto('/settings/access/users')
  await page.getByRole('button', { name: 'Moved Away' }).click()
  await expect(page.getByRole('dialog', { name: 'Moved Away' }).getByText('None', { exact: true })).toBeVisible()
})

test('a review leaves my own access to someone else, and can be cancelled', async ({ page }) => {
  await signIn(page, '/settings/security/reviews', person('administrator'))
  for (const name of ['About me', 'Never mind']) {
    await page.goto('/settings/security/reviews?new=1')
    const form = page.getByRole('dialog', { name: 'New review' })
    await form.getByLabel('Name').fill(name)
    await form.getByLabel('What to review').selectOption('role')
    await form.getByLabel('Role', { exact: true }).selectOption('Administrator')
    await form.getByRole('button', { name: 'Start review' }).click()
    await expect(page.getByText('Needs another reviewer, because it is about you')).toBeVisible()
    await expect(page.getByRole('button', { name: /^(Keep|Remove):/ })).toHaveCount(0)
    if (name === 'Never mind') {
      await page.getByRole('button', { name: 'Cancel review' }).click()
      await page.getByRole('button', { name: 'Yes, cancel this review' }).click()
      await expect(page.getByText('Cancelled', { exact: true })).toBeVisible()
    } else {
      await page.getByRole('button', { name: 'Complete review' }).click()
      await expect(page.getByText("Nobody's access changes.")).toBeVisible()
      await page.getByRole('button', { name: 'Yes, complete this review' }).click()
      await expect(page.getByRole('cell', { name: 'Not reviewed' })).toBeVisible()
    }
  }
})

test('session limits, a draft that connects to nothing, and the history of both', async ({ page }) => {
  const hosts = new Set<string>()
  page.on('request', (request) => hosts.add(new URL(request.url()).hostname))
  await signIn(page, '/settings/security/sso', person('administrator'))
  await page.getByLabel('Sign out without use after').selectOption('60 minutes')
  await page.getByLabel('Sign out in any case after').selectOption('8 hours')
  await page.getByRole('button', { name: 'Save limits' }).click()
  await expect(page.getByText('Saved.')).toBeVisible()
  await expect(page.getByText('End after 60 minutes without use, and after 8 hours in any case.')).toBeVisible()

  await page.getByRole('link', { name: 'SSO setup draft' }).click()
  await expect(page.getByText("Draft. Not connected. Saving this doesn't turn on SSO.")).toBeVisible()
  await expect(page.locator('form').getByRole('button')).toHaveText(['Save draft']) // no test, no switch
  await expect(page.getByRole('main').getByRole('button', { name: /test|connect|turn on/i })).toHaveCount(0)
  await page.getByLabel('Protocol').selectOption('OpenID Connect')
  await page.getByLabel('Issuer address').fill('login.example.com')
  await page.getByRole('button', { name: 'Save draft' }).click()
  await expect(page.getByText('Use an address that starts with https:// or urn:')).toBeVisible()
  await page.getByLabel('Issuer address').fill('https://login.example.com')
  await page.getByRole('button', { name: 'Save draft' }).click()
  await expect(page.getByText('Draft saved.')).toBeVisible()

  await page.getByRole('link', { name: 'Audit history' }).click()
  await page.getByLabel('Action').selectOption('SSO setup draft changed')
  await expect(page.getByRole('row')).toHaveCount(2)
  await expect(page.getByRole('row').nth(1)).toContainText('Test Administrator')
  await expect(page.getByText(/^Recorded since/)).toBeVisible()
  await page.getByLabel('From').fill('2099-01-01')
  await expect(page.getByText('Nothing matches these filters')).toBeVisible()
  await page.getByRole('button', { name: 'Clear filters' }).click()
  await expect(page.getByRole('row').nth(2)).toBeVisible()

  await page.goto('/settings/security/company-sign-in')
  await expect(page.getByText('Not connected', { exact: true })).toBeVisible()
  await expect(page.getByText('End after 60 minutes without use')).toBeVisible()
  expect([...hosts]).toEqual(['localhost'])
})

test('notices: a count on Home that follows, reading, and switches', async ({ page, browser }) => {
  await signIn(page, '/', person('administrator'))
  const temporary = await addPerson(page, 'Told Once', 'told.once', 'Analyst')
  const other = await elsewhere(browser, 'told.once', temporary)
  await chooseOwnPassword(other, temporary)
  const button = other.getByRole('link', { name: /^Notices/ })
  await expect(button).toHaveText('Notices1 unread') // the password they just changed

  await page.getByRole('button', { name: 'Told Once' }).click()
  await page.getByRole('button', { name: 'Change roles' }).click()
  await page.getByRole('checkbox', { name: 'Salesperson' }).check()
  await page.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.getByRole('button', { name: 'Change roles' })).toBeVisible()
  await other.evaluate(() => window.dispatchEvent(new Event('visibilitychange'))) // back to this window
  await expect(button).toHaveText('Notices2 unread')

  await button.click()
  await expect(other.getByRole('list', { name: 'Notices' })).toContainText('Your roles changed: added Salesperson.')
  await other.getByRole('button', { name: 'Mark as read: Your password was changed.' }).click()
  await expect(other.getByText('Unread', { exact: true })).toHaveCount(1)
  await other.getByRole('button', { name: 'Mark all as read' }).click()
  await expect(other.getByText('Unread', { exact: true })).toHaveCount(0)
  await expect(other.getByRole('checkbox', { name: /My password, roles/ })).toBeDisabled()
  await expect(other.getByRole('checkbox', { name: /needs a decision/ })).toHaveCount(0) // not theirs to decide
  await other.getByRole('checkbox', { name: 'My access request changed' }).click()
  await expect(other.getByRole('checkbox', { name: 'My access request changed' })).not.toBeChecked()
  await other.reload()
  await expect(other.getByRole('checkbox', { name: 'My access request changed' })).not.toBeChecked()

  await page.goto('/settings/security/company-sign-in')
  await page.getByRole('button', { name: 'Sign out Told Once, told.once, everywhere' }).click()
  await page.getByRole('button', { name: 'Yes, sign out Told Once everywhere' }).click()
  await expect(page.getByText('Told Once: 1 session ended.')).toBeVisible()
  await other.reload()
  await expect(other).toHaveURL(/\/login/)
})

const PAGES = [
  '/',
  '/settings/notifications',
  '/settings/security/reviews',
  '/settings/security/company-sign-in',
  '/settings/security/sso',
  '/settings/security/sso?tab=draft',
  '/settings/security/sso?tab=history',
]

test('a reviewer sees all of it and can change none of it', async ({ page }) => {
  await signIn(page, '/')
  for (const path of PAGES.slice(2)) {
    await page.goto(path)
    await expect(page.getByText('View only', { exact: true }), path).toBeVisible()
    const change = page.getByRole('main').getByRole('button', { name: /New|Save|Sign out|Keep|Remove|Complete/ })
    await expect(change, path).toHaveCount(0)
  }
})

for (const theme of ['light', 'dark']) {
  test(`security and notice pages are readable and fit a phone: ${theme}`, async ({ page }) => {
    await page.addInitScript((theme) => localStorage.setItem('theme', theme), theme)
    await signIn(page, '/settings/security/reviews?new=1', person('administrator'))
    await page.getByRole('dialog').getByLabel('Name').fill(`Look at it, ${theme}`)
    await page.getByRole('dialog').getByRole('button', { name: 'Start review' }).click()
    await page.getByText('Needs another reviewer, because it is about you').first().waitFor()
    for (const path of [new URL(page.url()).pathname + new URL(page.url()).search, ...PAGES]) {
      await page.goto(path)
      await page.waitForLoadState('networkidle')
      await page.getByRole('main').getByText('Loading').waitFor({ state: 'detached' })
      const lowest = await lowestContrast(page, 'main')
      expect(lowest.ratio, `${path}: ${lowest.text}`).toBeGreaterThanOrEqual(4.5)
      if (process.env.SCREENSHOTS)
        await page.screenshot({
          path: `${process.env.SCREENSHOTS}/e7${path.replace(/[\w-]{36}/, 'one').replace(/\W+/g, '-')}-${theme}.png`,
        })
      await page.setViewportSize({ width: 390, height: 844 })
      expect(await sideways(page), path).toBeLessThanOrEqual(0)
      await page.setViewportSize({ width: 1440, height: 900 })
    }
  })
}
