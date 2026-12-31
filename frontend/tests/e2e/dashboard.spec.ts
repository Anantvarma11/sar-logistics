import { expect, test, type Page } from '@playwright/test'
import { GUIDES } from '../../src/features/help/guides'
import { formatCount, formatDate, formatRupees } from '../../src/lib/format'
import { fixtures, lowestContrast, readExpected, signIn } from './helpers'

type Figures = [jobs: number, revenue: number, cost: number, gp: number]

const card = (page: Page, label: string) =>
  page.locator('main dl > div').filter({ has: page.locator('dt', { hasText: new RegExp(`^${label}$`) }) })

async function expectCards(page: Page, [jobs, revenue, cost, gp]: Figures) {
  await expect(card(page, 'Jobs')).toContainText(`Jobs${formatCount(jobs)}`)
  await expect(card(page, 'Revenue')).toContainText(formatRupees(revenue))
  await expect(card(page, 'Cost')).toContainText(formatRupees(cost))
  await expect(card(page, 'Gross profit')).toContainText(formatRupees(gp))
}

/** Adds up what a ranking shows, without its overall row. */
async function shownTotal(page: Page, name: string): Promise<[number, number]> {
  const rows = await page
    .getByRole('region', { name, exact: true })
    .locator('tbody tr')
    .evaluateAll((all) => all.map((row) => [...(row as HTMLTableRowElement).cells].map((cell) => cell.innerText)))
  const paise = (text: string) => Number(text.replace(/[₹,.]/g, '').replace('−', '-'))
  return rows
    .filter((cells) => cells[1]!.trim() !== 'Overall')
    .reduce(([jobs, revenue], cells) => [jobs + paise(cells[2]!), revenue + paise(cells[3]!)], [0, 0])
}

test('filters change every figure together, and a zone opens its jobs', async ({ page }) => {
  const expected = readExpected('expected_workbook.json')
  const wanted: Figures = expected.filter_check_city_Riverton_and_type_FCL
  await signIn(page, '/dashboard')
  await expectCards(page, expected.total)

  await page.getByRole('button', { name: /^Zone:/ }).click()
  await page.getByRole('checkbox', { name: 'Riverton' }).check()
  await page.keyboard.press('Escape')
  await page.getByRole('button', { name: /^Shipment type:/ }).click()
  await page.getByRole('checkbox', { name: 'FCL' }).check()
  await page.keyboard.press('Escape')
  await expectCards(page, wanted)
  for (const name of ['Zone ranking', 'Salesperson ranking', 'Trade lanes'])
    expect(await shownTotal(page, name), name).toEqual([wanted[0], wanted[1]])

  await page.reload() // the filters are in the address
  await expectCards(page, wanted)

  await page.getByRole('region', { name: 'Zone ranking' }).getByRole('button', { name: 'Riverton', exact: true }).click()
  const totals = page.getByRole('dialog').getByLabel('Total of these jobs')
  await expect(totals).toContainText(`Jobs${formatCount(wanted[0])}`)
  await expect(totals).toContainText(formatRupees(wanted[1]))
  await expect(page.getByRole('dialog')).toContainText('Within Shipment type: FCL')
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toBeHidden()

  await page.getByRole('button', { name: 'Clear filters' }).click()
  await expectCards(page, expected.total)
})

test('what the file cannot answer is unavailable, and negative margin is a real count', async ({ page }) => {
  const expected = readExpected('expected_workbook.json')
  await signIn(page, '/dashboard')
  await expect(card(page, 'Invoice to payment')).toContainText('Unavailable')
  await expect(card(page, 'Invoice to payment')).toContainText('No invoice date or payment date column')
  await expect(page.getByText('The file has no branch column.').last()).toBeVisible()
  const cannot = page.getByRole('list', { name: 'Cannot be checked' })
  await expect(cannot.getByRole('listitem')).toHaveCount(2)
  await expect(cannot).toContainText('No status or invoice date column')
  await expect(page.getByText(/^Latest date in the file: \d+ \w{3} \d{4}\.$/)).toBeVisible()

  const negative = page.getByRole('list', { name: 'Checked', exact: true }).getByRole('listitem').filter({ hasText: 'Negative margin' })
  await expect(negative).toContainText(String(expected.negative_margin))
  await negative.getByRole('button').click()
  await expect(page.getByRole('dialog').locator('tbody tr')).toHaveCount(expected.negative_margin)
  await expect(page.getByRole('dialog').locator('tbody')).toContainText('−₹')
  await page.keyboard.press('Escape')

  const branch = page.getByRole('group', { name: 'Filters' }).getByRole('button', { name: 'Branch', exact: true })
  await expect(branch).toHaveAttribute('aria-disabled', 'true')
  const reason = page.getByRole('tooltip').filter({ hasText: 'no branch column' })
  await expect(reason).toBeHidden()
  await branch.focus()
  await expect(reason).toBeVisible()

  await page.goto('/dashboard?branch=East')
  await expect(page.getByRole('alert')).toContainText("This filter can't be used. The file has no branch column.")
  await page.getByRole('button', { name: 'Clear filters' }).click()
  await expectCards(page, expected.total)
})

test('a file with more columns turns on its filters, branches and payment checks', async ({ page }) => {
  const expected = readExpected('expected_shipments.json')
  await signIn(page, '/data-hub/upload', `${process.env.E2E_USERNAME}-2`)
  await page.getByLabel('File').setInputFiles(`${fixtures}/shipments_fixture.csv`)
  await page.getByRole('button', { name: 'Process this file' }).click()
  await expect(page.getByText('Your file was processed.')).toBeVisible()
  await page.getByRole('link', { name: 'Dashboard' }).click()
  await expect(page.getByText('Your upload', { exact: true })).toBeVisible()
  await expectCards(page, expected.total)
  const { total, paid_jobs: paid } = expected.payment_days
  await expect(card(page, 'Invoice to payment')).toContainText(`${(total / paid).toFixed(1)} days`)
  await expect(page.getByRole('list', { name: 'Cannot be checked' })).toBeHidden()
  const checked = page.getByRole('list', { name: 'Checked', exact: true })
  for (const [label, key] of [
    ['Unpaid for more than 60 days', 'unpaid_over_60_days'],
    ['Delivered with no invoice', 'delivered_no_invoice'],
  ] as const)
    await expect(checked.getByRole('listitem').filter({ hasText: label })).toHaveText(new RegExp(`${expected.exceptions[key]}$`))
  const day = formatDate(expected.as_of)
  await expect(page.getByText(`Latest date in the file: ${day}. Unpaid days are counted to this date.`)).toBeVisible()
  await expect(page.getByRole('region', { name: 'Branch comparison' }).locator('tbody tr')).toHaveCount(
    Object.keys(expected.branch).length + 1,
  )
  await page.getByRole('button', { name: /^Direction:/ }).click()
  await page.getByRole('checkbox', { name: 'Export' }).check()
  await expectCards(page, expected.direction.Export)
})

for (const theme of ['light', 'dark']) {
  test(`the first screen holds the KPIs, zones and exceptions, and is readable: ${theme}`, async ({ page }) => {
    await page.addInitScript((theme) => localStorage.setItem('theme', theme), theme)
    await signIn(page, '/dashboard')
    const zones = page.getByRole('region', { name: 'Zone ranking' })
    const parts = [
      page.locator('main dl').first(),
      zones,
      page.getByRole('list', { name: 'Checked', exact: true }),
      page.getByRole('list', { name: 'Cannot be checked' }),
    ]
    for (const part of parts) {
      await expect(part).toBeVisible()
      const box = (await part.boundingBox())!
      expect(box.y + box.height).toBeLessThanOrEqual(900)
    }
    expect(await zones.evaluate((e) => e.scrollWidth - e.clientWidth)).toBeLessThanOrEqual(0)

    const lowest = await lowestContrast(page, 'main')
    expect(lowest.ratio, lowest.text).toBeGreaterThanOrEqual(4.5)

    // Both charts have a name, and every bar's figure is also in a table.
    await expect(page.locator('figcaption')).toHaveText(['Revenue', 'Gross profit'])
    const bars = page.locator('.recharts-bar-rectangle path')
    await expect(bars.first()).toBeVisible()
    await page.getByText('Show as a table').click()
    expect(await bars.count()).toBe(2 * (await page.getByRole('region', { name: 'Months' }).locator('tbody tr').count()))
  })
}

test('job lists open in the three ways that the Help Center names', async ({ page }) => {
  const [steps] = GUIDES.find(({ key }) => key === 'dashboard')!.parts
  expect(steps!.text.at(-1)).toContain(
    'select a name in a ranking, a month under "Show as a table", or a line under "Needs attention".',
  )
  await signIn(page, '/dashboard')
  const jobs = page.getByRole('dialog')
  const ways = [
    page.getByRole('region', { name: 'Zone ranking' }).locator('tbody button').first(),
    page.getByRole('region', { name: 'Months' }).getByRole('button').first(),
    page.locator('main section').filter({ hasText: 'Needs attention' }).getByRole('button', { name: 'No salesperson' }),
  ]
  await page.getByText('Show as a table').click()
  for (const way of ways) {
    await way.click()
    await expect(jobs.getByLabel('Total of these jobs')).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(jobs).toBeHidden()
  }
})
