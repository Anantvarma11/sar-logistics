import { expect, test, type Page } from '@playwright/test'
import { lowestContrast, person, sideways, signIn } from './helpers'

const menu = (page: Page) => page.getByRole('navigation', { name: 'Settings' })
const group = (page: Page, name: string) => menu(page).getByRole('button', { name, exact: true })

test('the settings menu works with the keyboard, Back, a refresh and a direct link', async ({ page }) => {
  await signIn(page, '/settings')
  await expect(page).toHaveURL('/settings/appearance')
  await expect(group(page, 'Personal')).toHaveAttribute('aria-expanded', 'true')
  await expect(group(page, 'Users & Access')).toHaveAttribute('aria-expanded', 'false')
  await expect(menu(page).getByRole('link', { name: 'Users' })).toBeHidden()

  await group(page, 'Users & Access').focus()
  await page.keyboard.press('Space')
  await expect(group(page, 'Users & Access')).toHaveAttribute('aria-expanded', 'true')
  await page.keyboard.press('Tab')
  await expect(menu(page).getByRole('link', { name: 'Users' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL('/settings/access/users')
  await expect(page.getByRole('heading', { name: 'Users', level: 1 })).toBeFocused()
  await expect(menu(page).getByRole('link', { name: 'Users' })).toHaveAttribute('aria-current', 'page')
  await expect(menu(page).locator('[aria-current=page]')).toHaveCount(1)

  await group(page, 'Personal').click() // closes one group and leaves the other open
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Users', level: 1 })).toBeVisible()
  await expect(group(page, 'Personal')).toHaveAttribute('aria-expanded', 'false')
  await expect(group(page, 'Users & Access')).toHaveAttribute('aria-expanded', 'true')

  await page.goBack()
  await expect(page.getByRole('heading', { name: 'Appearance', level: 1 })).toBeVisible()
  await expect(group(page, 'Personal')).toHaveAttribute('aria-expanded', 'true')

  await page.goto('/settings/security/sso')
  await expect(group(page, 'Access & Security')).toHaveAttribute('aria-expanded', 'true')
  await expect(page.getByRole('heading', { name: 'SSO & Security' })).toBeVisible()
  await page.goto('/settings/nothing-here')
  await expect(page.getByText('Page not found')).toBeVisible()
})

test('on a phone the settings menu is a button that closes after a choice', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await signIn(page, '/settings/appearance')
  await expect(menu(page)).toBeHidden()
  const button = page.getByRole('button', { name: 'Settings menu' })
  await button.click()
  await expect(button).toHaveAttribute('aria-expanded', 'true')
  await group(page, 'Users & Access').click()
  await menu(page).getByRole('link', { name: 'Roles & Permissions' }).click()
  await expect(page.getByRole('heading', { name: 'Roles & Permissions', level: 1 })).toBeVisible()
  await expect(menu(page)).toBeHidden()

  for (const path of ['appearance', 'access/users', 'access/roles', 'help', 'support']) {
    await page.goto(`/settings/${path}`)
    await page.getByRole('heading', { level: 1 }).waitFor()
    if (path.startsWith('access')) await page.getByRole('table').first().waitFor()
    expect(await sideways(page), path).toBeLessThanOrEqual(0)
  }
})

test('theme and table spacing apply at once and are remembered', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark' })
  await signIn(page, '/settings/appearance')
  const html = page.locator('html')
  const main = page.getByRole('main')
  await expect(html).toHaveAttribute('data-theme', 'dark')
  await expect(main.getByRole('button', { name: 'System' })).toHaveAttribute('aria-pressed', 'true')
  await page.emulateMedia({ colorScheme: 'light' })
  await expect(html).toHaveAttribute('data-theme', 'light')

  await main.getByRole('button', { name: 'Dark' }).click()
  await expect(html).toHaveAttribute('data-theme', 'dark')
  await page.getByRole('button', { name: 'Test Reviewer' }).click()
  await expect(page.locator('#profile').getByRole('button', { name: 'Dark' })).toHaveAttribute('aria-pressed', 'true')
  await page.locator('#profile').getByRole('button', { name: 'Light' }).click()
  await page.keyboard.press('Escape')
  await expect(main.getByRole('button', { name: 'Light' })).toHaveAttribute('aria-pressed', 'true')

  const rowHeight = async () => {
    await page.goto('/data-hub?tab=records')
    return (await page.getByRole('main').getByRole('row').nth(1).boundingBox())!.height
  }
  const comfortable = await rowHeight()
  await page.goto('/settings/appearance')
  await main.getByRole('button', { name: 'Compact' }).click()
  expect(await rowHeight()).toBeLessThan(comfortable)
  await page.goto('/settings/appearance')
  await expect(main.getByRole('button', { name: 'Compact' })).toHaveAttribute('aria-pressed', 'true')
  await expect(html).toHaveAttribute('data-theme', 'light')
})

for (const theme of ['light', 'dark']) {
  test(`every settings page is readable: ${theme}`, async ({ page }) => {
    await page.addInitScript((theme) => localStorage.setItem('theme', theme), theme)
    await signIn(page, '/settings/appearance', person('administrator'))
    for (const path of ['appearance', 'access/users', 'access/roles', 'help', 'support', 'security/sso']) {
      await page.goto(`/settings/${path}`)
      await page.getByRole('heading', { level: 1 }).waitFor()
      if (path.startsWith('access')) await page.getByRole('table').first().waitFor()
      const lowest = await lowestContrast(page, 'main')
      expect(lowest.ratio, `${path}: ${lowest.text}`).toBeGreaterThanOrEqual(4.5)
      if (process.env.SCREENSHOTS)
        await page.screenshot({ path: `${process.env.SCREENSHOTS}/settings-${path.replace('/', '-')}-${theme}.png` })
    }
    await page.goto('/settings/access/users')
    await page.getByRole('button', { name: 'Test Salesperson' }).click()
    await page.getByRole('list', { name: 'Permissions' }).waitFor()
    const lowest = await lowestContrast(page, 'dialog')
    expect(lowest.ratio, lowest.text).toBeGreaterThanOrEqual(4.5)
    if (process.env.SCREENSHOTS)
      await page.screenshot({ path: `${process.env.SCREENSHOTS}/settings-user-${theme}.png` })
  })
}

test('the page title shows a focus ring after the keyboard, and none after a mouse click', async ({ page }) => {
  await signIn(page, '/settings/appearance')
  const title = page.getByRole('heading', { level: 1 })
  const ring = () => title.evaluate((e) => getComputedStyle(e).outlineStyle)
  await page.getByRole('button', { name: 'Users & Access' }).click()
  await page.keyboard.press('Tab') // to the first link, which is then clicked with the mouse
  await page.getByRole('link', { name: 'Users', exact: true }).click()
  await expect(title).toHaveText('Users')
  await expect(title).toBeFocused()
  expect(await ring()).toBe('none')
  await page.getByRole('link', { name: 'Appearance' }).focus()
  await page.keyboard.press('Enter')
  await expect(title).toHaveText('Appearance')
  await expect(title).toBeFocused()
  expect(await ring()).toBe('solid')
})
