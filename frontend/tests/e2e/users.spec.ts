import { expect, test, type Browser, type Page } from '@playwright/test'
import { person, signIn } from './helpers'

const OWN_PASSWORD = 'a much better sentence'

/** Adds someone through the page and returns the temporary password it showed. */
async function addPerson(page: Page, name: string, username: string, role: string) {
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
async function elsewhere(browser: Browser, username: string, password: string) {
  const page = await (await browser.newContext()).newPage()
  await page.goto('/login')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  return page
}

async function openUser(page: Page, name: string) {
  await page.getByRole('button', { name }).click()
  const drawer = page.getByRole('dialog', { name })
  await drawer.getByRole('list', { name: 'Permissions' }).waitFor()
  return drawer
}

async function chooseOwnPassword(page: Page, temporary: string) {
  await expect(page.getByRole('heading', { name: 'Choose your own password' })).toBeVisible()
  await page.getByLabel('Current password').fill(temporary)
  await page.getByLabel('New password', { exact: true }).fill(OWN_PASSWORD)
  await page.getByLabel('Repeat the new password').fill(OWN_PASSWORD)
  await page.getByRole('button', { name: 'Change password' }).click()
  await page.getByRole('navigation', { name: 'Main' }).waitFor()
}

test('an account from its first day to its last', async ({ page, browser }) => {
  await signIn(page, '/settings/access/users', person('administrator'))
  await expect(page.getByText('no HR system is connected')).toBeVisible()
  const temporary = await addPerson(page, 'First Day', 'first.day', 'Salesperson')
  expect(temporary).toHaveLength(24)
  await page.reload()
  expect(await page.content()).not.toContain(temporary)

  const other = await elsewhere(browser, 'first.day', temporary)
  await chooseOwnPassword(other, temporary)
  await other.goto('/data-hub')
  await expect(other.getByText("Your account can't open this page")).toBeVisible()

  // A new role works without signing in again.
  const drawer = await openUser(page, 'First Day')
  await expect(drawer.getByText('Account added')).toBeVisible()
  await drawer.getByRole('button', { name: 'Change roles' }).click()
  await drawer.getByRole('checkbox', { name: 'Analyst' }).check()
  await drawer.getByRole('button', { name: 'Save changes' }).click()
  const dashboard = drawer.getByRole('listitem').filter({ hasText: 'See the Dashboard and its job lists' })
  await expect(dashboard).toContainText('From Analyst and Salesperson')
  await expect(drawer.getByText('Roles changed: added Analyst')).toBeVisible()
  await other.reload()
  await expect(other.getByRole('heading', { name: 'Data Hub' })).toBeVisible()

  await drawer.getByRole('button', { name: 'Edit' }).click()
  await drawer.getByLabel('Job title').fill('Coordinator')
  await drawer.getByLabel('Contact email').fill('not an address')
  await drawer.getByRole('button', { name: 'Save changes' }).click()
  await expect(drawer.getByText("This doesn't look like an email address.")).toBeVisible()
  await drawer.getByLabel('Contact email').fill('first.day@example.com')
  await drawer.getByRole('button', { name: 'Save changes' }).click()
  await expect(drawer.getByText('Contact email (not verified)')).toBeVisible()

  await drawer.getByRole('button', { name: 'Sign out everywhere' }).click()
  await expect(drawer.getByText('Every session ends at once (1 now).')).toBeVisible()
  await drawer.getByRole('button', { name: 'Yes, sign out everywhere' }).click()
  await expect(drawer.getByText('1 session ended.')).toBeVisible()
  await other.reload()
  await expect(other).toHaveURL(/\/login/)

  await drawer.getByRole('button', { name: 'Reset password' }).click()
  await drawer.getByRole('button', { name: 'Yes, reset password' }).click()
  const second = await drawer.getByLabel('Temporary password').innerText()
  await drawer.getByRole('button', { name: 'Done' }).click()
  const refused = await elsewhere(browser, 'first.day', OWN_PASSWORD)
  await expect(refused.getByRole('alert')).toHaveText('The username or password is incorrect.')
  const again = await elsewhere(browser, 'first.day', second)
  await expect(again.getByRole('heading', { name: 'Choose your own password' })).toBeVisible()

  await drawer.getByRole('button', { name: 'Deactivate' }).click()
  await drawer.getByRole('button', { name: 'Yes, deactivate' }).click()
  await expect(drawer.getByRole('button', { name: 'Reactivate' })).toBeVisible()
  await again.reload()
  await expect(again).toHaveURL(/\/login/)
  await drawer.getByRole('button', { name: 'Close' }).click()
  await page.getByLabel('Status').selectOption('deactivated')
  await expect(page.getByRole('row').filter({ hasText: 'first.day' })).toContainText('Deactivated')
  await page.getByLabel('Search users').fill('nobody by this name')
  await expect(page.getByText('No users match')).toBeVisible()
})

test('a half-filled form asks before it closes', async ({ page }) => {
  await signIn(page, '/settings/access/users', person('administrator'))
  await page.getByRole('button', { name: 'Add user' }).click()
  const drawer = page.getByRole('dialog', { name: 'Add user' })
  await drawer.getByLabel('Display name').fill('Half')
  const questions: string[] = []
  page.once('dialog', (dialog) => (questions.push(dialog.message()), void dialog.dismiss()))
  await drawer.getByRole('button', { name: 'Close' }).click()
  await expect(drawer.getByLabel('Display name')).toHaveValue('Half')
  page.once('dialog', (dialog) => (questions.push(dialog.message()), void dialog.accept()))
  await page.keyboard.press('Escape')
  await expect(drawer).toHaveCount(0)
  expect(questions).toEqual(Array(2).fill('Leave without saving? Your changes will be lost.'))
})

test('a reviewer can look at users and roles but not change them', async ({ page }) => {
  await signIn(page, '/settings/access/users')
  await expect(page.getByText('View only')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Add user' })).toHaveCount(0)
  const drawer = await openUser(page, 'Test Administrator')
  await expect(drawer.getByText('Contact email')).toHaveCount(0)
  await expect(drawer.getByRole('button')).toHaveCount(1) // only Close
  await drawer.getByRole('button', { name: 'Close' }).click()
  await page.goto('/settings/access/roles')
  await expect(
    page
      .getByRole('table', { name: 'Roles' })
      .or(page.getByRole('region', { name: 'Roles' }))
      .first(),
  ).toBeVisible()
  await expect(page.getByText('Built-in, locked')).toHaveCount(5)
  await expect(page.getByRole('button', { name: 'Create role' })).toHaveCount(0)
  expect(
    (await page.request.post('/api/access/roles', { data: {}, headers: { Origin: 'http://localhost:5174' } })).status(),
  ).toBe(403)
})

test('someone without access settings sees why', async ({ page }) => {
  await signIn(page, '/settings/access/users', person('salesperson'))
  await expect(page.getByText('It needs permission to see users.')).toBeVisible()
  await page.goto('/settings/access/roles')
  await expect(page.getByText('It needs permission to see roles.')).toBeVisible()
})

test('a custom role: create from another, see the effect of an edit, and delete when nobody holds it', async ({
  page,
}) => {
  await signIn(page, '/settings/access/roles', person('administrator'))
  await page.getByRole('button', { name: 'Create role' }).click()
  const create = page.getByRole('dialog', { name: 'Create role' })
  await create.getByLabel('Name').fill('Night desk')
  await create.getByLabel('Start from').selectOption({ label: 'Analyst' })
  await expect(create.getByRole('checkbox', { name: 'Preview and upload files' })).toBeChecked()
  await create.getByRole('checkbox', { name: 'Preview and upload files' }).uncheck()
  await create.getByRole('button', { name: 'Create role' }).click()
  await expect(create).toHaveCount(0)

  const row = page
    .getByRole('region', { name: 'Roles', exact: true })
    .getByRole('row')
    .filter({ hasText: 'Night desk' })
  await expect(row).toContainText('Custom')
  await addPerson(page, 'Night Person', 'night.person', 'Night desk')
  await page.goto('/settings/access/roles')
  await expect(row.getByRole('button', { name: 'Delete' })).toBeDisabled()

  await row.getByRole('button', { name: 'Edit' }).click()
  const edit = page.getByRole('dialog', { name: 'Edit Night desk' })
  await edit.getByRole('checkbox', { name: 'See their own enquiries' }).check()
  await edit.getByRole('checkbox', { name: 'See the Dashboard' }).uncheck()
  await edit.getByRole('button', { name: 'Check the effect' }).click()
  await expect(edit.getByText('1 person holds this role')).toBeVisible()
  await expect(edit.getByText('1 person gains: See their own enquiries')).toBeVisible()
  await expect(edit.getByText('1 person loses: See the Dashboard and its job lists')).toBeVisible()
  await edit.getByRole('button', { name: 'Save role' }).click()
  await expect(edit).toHaveCount(0)

  await page.goto('/settings/access/users')
  const drawer = await openUser(page, 'Night Person')
  await expect(drawer.getByText('See their own enquiries')).toBeVisible()
  await drawer.getByRole('button', { name: 'Change roles' }).click()
  await drawer.getByRole('checkbox', { name: 'Night desk' }).uncheck()
  await drawer.getByRole('checkbox', { name: 'Reviewer' }).check()
  await drawer.getByRole('button', { name: 'Save changes' }).click()
  await expect(drawer.getByRole('button', { name: 'Change roles' })).toBeVisible()
  await page.goto('/settings/access/roles')
  await row.getByRole('button', { name: 'Delete' }).click()
  await page.getByRole('button', { name: 'Yes, delete Night desk' }).click()
  await expect(row).toHaveCount(0)
})
