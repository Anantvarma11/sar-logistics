import { readFileSync } from 'node:fs'
import type { Page } from '@playwright/test'

export const fixtures = '../data/fixtures'
export const readExpected = (name: string) => JSON.parse(readFileSync(`${fixtures}/${name}`, 'utf8'))

export async function signIn(page: Page, path = '/') {
  await page.goto(path)
  await page.getByLabel('Username').fill(process.env.E2E_USERNAME!)
  await page.getByLabel('Password', { exact: true }).fill(process.env.E2E_PASSWORD!)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('navigation', { name: 'Main' }).waitFor()
}
