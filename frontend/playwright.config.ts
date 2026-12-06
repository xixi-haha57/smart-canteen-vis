import { defineConfig, devices } from '@playwright/test'

const port = Number(process.env.CANTEEN_PREVIEW_PORT ?? 4173)
const baseURL = `http://127.0.0.1:${port}/smart-canteen-vis/`
const channel = process.env.CANTEEN_BROWSER_CHANNEL

export default defineConfig({
  testDir: './e2e',
  testMatch: [
    '**/site.e2e.ts',
    '**/student-dining.e2e.ts',
    ...(process.env.CANTEEN_SIMULATION_E2E ? ['**/simulation.e2e.ts'] : []),
    ...(process.env.CANTEEN_ZIGZAG_E2E ? ['**/zigzag.e2e.ts'] : []),
    ...(process.env.CANTEEN_STAGE05_E2E ? ['**/experiments.e2e.ts'] : []),
    ...(process.env.CANTEEN_SURVEY_E2E ? ['**/survey.e2e.ts'] : []),
  ],
  use: { baseURL, channel },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] } },
    { name: 'mobile', use: { ...devices['Pixel 7'] } },
  ],
  webServer: process.env.CANTEEN_EXTERNAL_PREVIEW ? undefined : {
    command: `node ./node_modules/vite/bin/vite.js preview --host 127.0.0.1 --strictPort --port ${port}`,
    url: baseURL,
    reuseExistingServer: false,
  },
})
