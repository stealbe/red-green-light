import { defineConfig, devices } from "@playwright/test"
import path from "node:path"

// Keep the downloaded browsers inside the project (also what CI should use).
process.env.PLAYWRIGHT_BROWSERS_PATH ??= path.join(import.meta.dirname, ".playwright-browsers")

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1, // one backend instance, one active round
  timeout: 45_000,
  expect: { timeout: 12_000 },
  reporter: [["list"]],
  use: {
    baseURL: "http://localhost:5173",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  // The suite changes config, sources and rounds, so it must run against its OWN servers. Never
  // reuse a developer's running backend (that silently rewrote its settings once): if ports 8000
  // or 5173 are busy, Playwright fails loudly instead. Stop `dev.ps1` before `npm run e2e`.
  webServer: [
    {
      command: "uv run --locked python -m uvicorn main:app --port 8000 --log-level warning",
      cwd: "../backend",
      url: "http://127.0.0.1:8000/api/status",
      reuseExistingServer: false,
      timeout: 120_000,
      env: { APP_ENV: "testing" },
    },
    {
      command: "npm run dev",
      url: "http://localhost:5173",
      reuseExistingServer: false,
      timeout: 60_000,
    },
  ],
})
