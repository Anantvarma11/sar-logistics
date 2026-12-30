import { expect, test, type Page } from '@playwright/test'
import { addPerson, chooseOwnPassword, elsewhere, person, signIn } from './helpers'

const PROJECT = 'Sales and Operations Review'
const project = (page: Page, name = PROJECT) => page.getByRole('region', { name, exact: true })

async function giveAccess(page: Page, who: string) {
  await page.goto('/settings/access/projects')
  await project(page).getByLabel('Give access to').selectOption({ label: who })
  await project(page).getByRole('button', { name: 'Give access' }).click()
  await expect(project(page).getByRole('button', { name: `Remove ${who.replace(/ \(.*/, '')}` })).toBeVisible()
}

test('a new user opens the dataset after a request, loses it, and gets it back through a team', async ({
  page,
  browser,
}) => {
  test.slow()
  await signIn(page, '/', person('administrator'))
  const temporary = await addPerson(page, 'New Starter', 'new.starter', 'Analyst')
  const starter = await elsewhere(browser, 'new.starter', temporary)
  await chooseOwnPassword(starter, temporary)

  // The role opens the pages, and without a project they have nothing to show.
  await expect(starter.getByText('No dataset available').first()).toBeVisible()
  await starter.goto('/data-hub')
  await expect(starter.getByText('No dataset available')).toBeVisible()
  await starter.goto('/dashboard')
  await expect(starter.getByText('No dataset available')).toBeVisible()
  await starter.getByRole('link', { name: 'Request access' }).click()
  const form = starter.getByRole('dialog', { name: 'Request access' })
  await form.getByRole('radio', { name: PROJECT }).check()
  await form.getByLabel('Why do you need it?').fill('I check the monthly figures.')
  await form.getByRole('button', { name: 'Send request' }).click()
  await expect(form).toHaveCount(0)

  await page.goto('/settings/access/requests')
  const request = page.getByRole('article', { name: `${PROJECT}, New Starter` })
  await request.getByRole('button', { name: 'Start review' }).click()
  await request.getByRole('button', { name: 'Approve' }).click()
  await request.getByRole('button', { name: 'Yes, approve' }).click()
  await expect(request).toHaveCount(0)
  await starter.goto('/dashboard')
  await expect(starter.getByText('Revenue').first()).toBeVisible()

  await page.goto('/settings/access/projects')
  // A time and not only a date, because the server's date is still yesterday in the early morning in India.
  await expect(project(page).getByRole('row', { name: /New Starter/ })).toContainText(/ 20\d\d, \d\d:\d\d/)
  await project(page).getByRole('button', { name: 'Remove New Starter' }).click()
  await page.getByRole('button', { name: 'Yes, remove New Starter' }).click()
  await expect(project(page).getByRole('button', { name: 'Remove New Starter' })).toHaveCount(0)
  await starter.reload()
  await expect(starter.getByText('No dataset available')).toBeVisible()

  await page.goto('/settings/organization/business-units')
  await page.getByRole('button', { name: 'Add business unit' }).click()
  await page.getByRole('dialog').getByLabel('Name').fill('Test Unit')
  await page.getByRole('dialog').getByRole('button', { name: 'Add business unit' }).click()
  await expect(page.getByRole('row', { name: /Test Unit/ })).toContainText('Active')
  await page.goto('/settings/organization/teams')
  await page.getByRole('button', { name: 'Add team' }).click()
  const adding = page.getByRole('dialog', { name: 'Add team' })
  await adding.getByLabel('Name').fill('Test Team')
  await adding.getByLabel('Business unit (optional)').selectOption('Test Unit')
  await adding.getByRole('button', { name: 'Add team' }).click()
  await expect(page.getByRole('row', { name: /Test Team/ })).toContainText('Test Unit')
  await giveAccess(page, 'Test Team')

  await page.goto('/settings/organization/teams')
  await page.getByRole('button', { name: 'Test Team' }).click()
  const team = page.getByRole('dialog', { name: 'Test Team' })
  await expect(team).toContainText(PROJECT)
  await team.getByLabel('Add a member').selectOption({ label: 'New Starter (new.starter)' })
  await expect(team.getByRole('status')).toHaveText(`Joining also lets New Starter open ${PROJECT}.`)
  await team.getByRole('button', { name: 'Add to the team' }).click()
  await expect(team.getByRole('list', { name: 'Members' })).toContainText('New Starter')
  await starter.reload()
  await expect(starter.getByText('No dataset available')).toHaveCount(0)
  await expect(starter.getByText('Revenue').first()).toBeVisible()

  await team.getByRole('button', { name: 'Deactivate' }).click()
  await team.getByRole('button', { name: 'Yes, deactivate' }).click()
  await expect(team.getByRole('button', { name: 'Reactivate' })).toBeVisible()
  await starter.reload()
  await expect(starter.getByText('No dataset available')).toBeVisible()
})

test('moving the dataset to another project takes it away from everyone else', async ({ page, browser }) => {
  await signIn(page, '/settings/access/projects', person('administrator'))
  const other = await (await browser.newContext()).newPage()
  await signIn(other, '/dashboard', person('manager'))
  await expect(other.getByText('Revenue').first()).toBeVisible()
  await page.getByRole('button', { name: 'Add project' }).click()
  const form = page.getByRole('dialog', { name: 'Add project' })
  await form.getByLabel('Name').fill('Closed Project')
  await form.getByRole('button', { name: 'Add project' }).click()
  await expect(project(page, 'Closed Project')).toContainText('Nobody has access yet.')
  await expect(project(page, 'Closed Project')).toContainText("You can't open this project.")
  const closed = project(page, 'Closed Project')
  await closed.getByLabel('Give access to').selectOption({ label: `Test Administrator (${person('administrator')})` })
  await closed.getByRole('button', { name: 'Give access' }).click()
  await expect(closed).toContainText('You can open this project.')

  await project(page).getByRole('combobox', { name: /^Move/ }).selectOption('Closed Project')
  await page.getByRole('button', { name: 'Yes, move this dataset to Closed Project' }).click()
  await expect(closed).toContainText('1 dataset.')
  await other.reload()
  await expect(other.getByText('No dataset available')).toBeVisible()

  await closed.getByRole('combobox', { name: /^Move/ }).selectOption(PROJECT)
  await page.getByRole('button', { name: `Yes, move this dataset to ${PROJECT}` }).click()
  await expect(project(page)).toContainText('1 dataset.')
  await other.reload()
  await expect(other.getByText('Revenue').first()).toBeVisible()
})
