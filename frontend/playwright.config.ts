import { defineConfig, devices } from '@playwright/test'

const externalBaseURL = process.env.E2E_BASE_URL

export default defineConfig({
  testDir: './tests',
  timeout: 120_000,
  use: { baseURL: externalBaseURL || 'http://127.0.0.1:5173', trace: 'on-first-retry' },
  webServer: externalBaseURL
    ? undefined
    : { command: 'npm run dev', url: 'http://127.0.0.1:5173', reuseExistingServer: true },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
})
