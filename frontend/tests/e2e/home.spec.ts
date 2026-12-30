import { expect, test, type Page } from '@playwright/test'
import { signIn } from './helpers'

/** Every label and value in a list of figures. */
const figures = async (page: Page, inside: string): Promise<Record<string, string>> =>
  Object.fromEntries(
    await page.locator(`${inside} dl > div`).evaluateAll((all) =>
      all.map((pair) => {
        const value = pair.querySelector('dd')!
        return [pair.querySelector('dt')!.innerText, value.innerText.split('\n')[0]!.trim()]
      }),
    ),
  )

test('Home shows the same figures as the three pages, and each block opens its page', async ({ page }) => {
  await signIn(page, '/', `${process.env.E2E_USERNAME}-9`)
  const block = (name: string) => page.locator('main section').filter({ has: page.getByRole('heading', { name }) })
  await expect(block('CRM')).toContainText('No enquiries yet')
  await expect(block('Dashboard')).toContainText('Unavailable')
  await expect(block('Dashboard')).toContainText(
    'Cannot be checked: unpaid for more than 60 days, delivered with no invoice.',
  )

  await page.goto('/crm')
  await page.getByRole('button', { name: 'Add sample enquiries' }).click()
  await expect(page.getByText('7 samples added.')).toBeVisible()
  await page.getByRole('link', { name: 'Home' }).click()
  await expect(block('CRM')).toContainText('Includes 7 sample enquiries.')
  const home = await figures(page, 'main section')

  await block('Data Hub').click({ position: { x: 40, y: 200 } }) // anywhere in the block works
  await expect(page.getByRole('heading', { name: 'Data Hub' })).toBeVisible()
  await page.getByRole('region', { name: 'Step by step' }).waitFor()
  const hub = await figures(page, 'main')
  for (const name of ['Rows received', 'Usable jobs', 'Excluded', 'On hold', 'Quality score'])
    expect(hub[name], name).toBe(home[name])
  await page.getByRole('link', { name: 'Send to branches' }).click()
  await expect(page.getByText(`${home['Corrections for branches']} corrections to make`)).toBeVisible()

  await page.goto('/')
  await block('Dashboard').click()
  await page.getByRole('region', { name: 'Zone ranking' }).waitFor()
  const dashboard = await figures(page, 'main')
  for (const name of ['Revenue', 'Gross profit', 'GP %', 'Invoice to payment'])
    expect(dashboard[name], name).toBe(home[name])
  await expect(page.getByRole('listitem').filter({ hasText: 'Negative margin' })).toContainText(
    home['Jobs with negative margin']!,
  )

  await page.goto('/')
  await block('CRM').click()
  const cards = page.getByRole('group', { name: /^Follow-ups on/ }).getByRole('button')
  await expect(cards).toHaveText([
    `Overdue${home['Overdue follow-ups']}`,
    `Due today${home['Due today']}`,
    `Upcoming${home.Upcoming}`,
  ])
  for (const stage of ['New', 'Quoted', 'Won', 'Lost'])
    await expect(page.getByRole('option', { name: `${stage} (${home[`Stage: ${stage}`]})` })).toBeAttached()
})
