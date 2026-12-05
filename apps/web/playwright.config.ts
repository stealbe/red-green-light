import { defineConfig, devices } from "@playwright/test"
import path from "node:path"

// Keep the downloaded browsers inside the project (also what CI should use).
process.env.PLAYWRIGHT_BROWSERS_PATH ??= path.join(import.meta.dirname, ".playwright-browsers")

// The suite changes config, sources and rounds, so it runs against its OWN servers and never
// reuses a developer's (that once silently rewrote a running backend's settings). The ports are
// configurable so it can run next to `dev.ps1`: E2E_WEB_PORT=5183 E2E_BACKEND_PORT=8100 npm run e2e
const webPort = Number(process.env.E2E_WEB_PORT ?? 5173)
const backendPort = Number(process.env.E2E_BACKEND_PORT ?? 8000)

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1, // one backend instance, one active round
  timeout: 45_000,
  expect: { timeout: 12_000 },
  reporter: [["list"]],
  use: {
    baseURL: `http://localhost:${webPort}`,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  // If a port is busy Playwright fails loudly instead of touching whatever runs there.
  webServer: [
    {
      command: `uv run --locked python -m uvicorn main:app --port ${backendPort} --log-level warning`,
      cwd: "../backend",
      url: `http://127.0.0.1:${backendPort}/health`,
      reuseExistingServer: false,
      timeout: 120_000,
      env: { APP_ENV: "testing" },
    },
    {
      command: "node node_modules/vite/bin/vite.js --bypass-lock",
      url: `http://localhost:${webPort}`,
      reuseExistingServer: false,
      timeout: 60_000,
      env: { RLGL_WEB_PORT: String(webPort), RLGL_BACKEND_PORT: String(backendPort) },
    },
  ],
})
