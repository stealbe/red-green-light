import { defineConfig, devices } from "@playwright/test"
import path from "node:path"

// The landing page is static and has no backend: serve the production build under the same
// sub-path as GitHub Pages and test it in a real browser.
process.env.PLAYWRIGHT_BROWSERS_PATH ??= path.join(import.meta.dirname, ".playwright-browsers")

export default defineConfig({
  testDir: "./e2e-landing",
  fullyParallel: false,
  workers: 1,
  timeout: 60_000,
  expect: { timeout: 12_000 },
  reporter: [["list"]],
  use: {
    baseURL: "http://localhost:4173/red-green-light/",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command:
      "npm run build:landing && node node_modules/vite/bin/vite.js preview -c vite.landing.config.ts --port 4173 --strictPort",
    url: "http://localhost:4173/red-green-light/",
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },
})
