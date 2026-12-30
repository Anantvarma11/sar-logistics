import { randomBytes } from 'node:crypto'
import { defineConfig } from '@playwright/test'

// Playwright loads this file again in each worker. The first load sets the password for all of them.
process.env.E2E_USERNAME ??= 'browser-test'
process.env.E2E_PASSWORD ??= randomBytes(18).toString('base64url')

const origin = 'http://localhost:5174'

export default defineConfig({
  testDir: 'tests/e2e',
  use: { baseURL: origin, viewport: { width: 1440, height: 900 }, actionTimeout: 10_000 },
  projects: [
    { name: 'together', testIgnore: '*.alone.spec.ts' },
    // These change what every account sees, so they wait until the others are done.
    { name: 'alone', testMatch: '*.alone.spec.ts', dependencies: ['together'] },
  ],
  webServer: [
    {
      command: 'uv run python -m tests.e2e_server',
      cwd: '../backend',
      url: 'http://127.0.0.1:8001/api/health',
      env: { APP_ORIGIN: origin },
    },
    {
      command: 'npx vite --port 5174',
      url: origin,
      env: { API_TARGET: 'http://127.0.0.1:8001' },
    },
  ],
})
