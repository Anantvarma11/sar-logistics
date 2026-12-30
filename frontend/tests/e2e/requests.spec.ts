import { expect, test } from '@playwright/test'
import { lowestContrast, person, sideways, signIn } from './helpers'

const WHY = 'I check the uploads every Monday.\nThe branch asked me to.'

test('a salesperson asks for Analyst, an administrator approves, and the Data Hub opens at once', async ({
  page,
  browser,
}) => {
  await signIn(page, '/data-hub', person('salesperson'))
  await page.getByRole('link', { name: 'Request access' }).click()
  const form = page.getByRole('dialog', { name: 'Request access' })
  await expect(form.getByText('You already have this role.')).toBeVisible()
  await form.getByRole('radio', { name: 'Analyst' }).check()
  await form.getByLabel('Why do you need it?').fill(WHY)
  await form.getByRole('button', { name: 'Send request' }).click()
  await expect(form).toHaveCount(0)
  await expect(page).toHaveURL('/settings/access/requests?tab=pending')
  const mine = page.getByRole('article', { name: 'Analyst, You' })
  await expect(mine).toContainText('The branch asked me to.')
  await expect(mine.getByRole('button')).toHaveCount(0)

  const office = await (await browser.newContext()).newPage()
  await signIn(office, '/', person('administrator'))
  const line = office.getByRole('link', { name: /Access requests waiting for you/ })
  await expect(line).toContainText('1')
  await line.click()
  await expect(office.getByRole('link', { name: 'Waiting for me (1)' })).toHaveAttribute('aria-current', 'page')
  const request = office.getByRole('article', { name: 'Analyst, Test Salesperson' })
  await request.getByRole('button', { name: 'Start review' }).click()
  await request.getByRole('button', { name: 'Approve' }).click()
  await request.getByLabel('Note (optional)').fill('Welcome aboard.')
  await request.getByRole('button', { name: 'Yes, approve' }).click()
  await expect(office.getByText('Nothing is waiting for you')).toBeVisible()
  await office.getByRole('link', { name: 'Approved (1)' }).click()
  await expect(request).toContainText('Handled by Test Administrator')

  await page.goto('/data-hub')
  await expect(page.getByRole('navigation', { name: 'Data Hub sections' })).toBeVisible()
  await page.goto('/profile?tab=requests')
  await expect(mine).toContainText('Note: Welcome aboard.')
  await page.getByRole('link', { name: 'Roles & Permissions' }).click()
  await expect(page.getByRole('listitem').filter({ hasText: 'Preview and upload files' })).toContainText('From Analyst')

  // Give the account back as it was, for the other tests that use it.
  await office.goto('/settings/access/users')
  await office.getByRole('button', { name: 'Test Salesperson' }).click()
  await office.getByRole('button', { name: 'Change roles' }).click()
  await office.getByRole('checkbox', { name: 'Analyst' }).uncheck()
  await office.getByRole('button', { name: 'Save changes' }).click()
  await expect(office.getByRole('button', { name: 'Change roles' })).toBeVisible()
})

test('my profile: details, password, other sessions and activity', async ({ page, browser }) => {
  await signIn(page, '/', person('manager'))
  await page.getByRole('button', { name: 'Test Manager' }).click()
  await page.locator('#profile').getByRole('link', { name: 'My Profile' }).click()
  await expect(page).toHaveURL('/profile')

  const other = await (await browser.newContext()).newPage()
  await signIn(other, '/', person('manager'))
  await page.reload()
  await expect(page.getByText('and in 1 other session')).toBeVisible()
  await page.getByRole('button', { name: 'Sign out other sessions' }).click()
  await page.getByRole('button', { name: 'Yes, sign out other sessions' }).click()
  await expect(page.getByText('1 session ended. You are signed in here only.')).toBeVisible()
  await other.reload()
  await expect(other).toHaveURL(/\/login/)

  await page.getByRole('button', { name: 'Edit' }).click()
  await page.getByLabel('Job title').fill('Branch lead')
  page.once('dialog', (dialog) => void dialog.dismiss())
  await page.getByRole('link', { name: 'Home' }).click()
  await expect(page.getByLabel('Job title')).toHaveValue('Branch lead') // asked, and stayed
  await page.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.getByText('Branch lead')).toBeVisible()

  await page.getByRole('button', { name: 'Change password' }).click()
  await page.getByLabel('Current password').fill('not my password')
  await page.getByLabel('New password', { exact: true }).fill('a better sentence')
  await page.getByLabel('Repeat the new password').fill('a better sentence')
  await page.getByRole('button', { name: 'Change password' }).click()
  await expect(page.getByRole('alert')).toHaveText('The current password is incorrect.')

  await page.getByRole('link', { name: 'Activity' }).click()
  await expect(page.getByRole('list', { name: 'Recent activity' })).toContainText('Other sessions signed out')
  await expect(page.getByText('Recorded since')).toBeVisible()
})

test('a shared account sees its profile but cannot change it', async ({ page }) => {
  await signIn(page, '/profile')
  await expect(page.getByText('its details and password can only be changed by an administrator')).toBeVisible()
  await expect(page.getByRole('main').getByRole('button')).toHaveCount(0)
  await page.goto('/settings/access/requests?new=1')
  const administrator = page.getByRole('dialog').getByRole('radio', { name: 'Administrator' })
  await expect(administrator).toBeDisabled()
  await expect(page.getByRole('dialog')).toContainText("A shared account can't have this permission")
})

for (const theme of ['light', 'dark']) {
  test(`profile and requests are readable and fit a phone: ${theme}`, async ({ page }) => {
    await page.addInitScript((theme) => localStorage.setItem('theme', theme), theme)
    await signIn(page, '/profile', person('reviewer'))
    for (const path of [
      '/profile',
      '/profile?tab=permissions',
      '/profile?tab=requests',
      '/profile?tab=activity',
      '/settings/access/requests',
    ]) {
      await page.goto(path)
      const ready = page.getByRole('main').getByText(/Member since|From Reviewer|asked for anything|Recorded since/)
      await ready
        .or(page.getByRole('navigation', { name: 'Requests by status' }))
        .first()
        .waitFor()
      const lowest = await lowestContrast(page, 'main')
      expect(lowest.ratio, `${path}: ${lowest.text}`).toBeGreaterThanOrEqual(4.5)
      if (process.env.SCREENSHOTS)
        await page.screenshot({ path: `${process.env.SCREENSHOTS}/e4${path.replace(/\W+/g, '-')}-${theme}.png` })
      await page.setViewportSize({ width: 390, height: 844 })
      expect(await sideways(page), path).toBeLessThanOrEqual(0)
      await page.setViewportSize({ width: 1440, height: 900 })
    }
  })
}
