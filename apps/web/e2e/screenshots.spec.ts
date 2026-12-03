import { test, type APIRequestContext } from "@playwright/test"

// Manual visual review aid, not part of the regular suite: E2E_SHOTS_DIR=<dir> npx playwright test screenshots
const dir = process.env.E2E_SHOTS_DIR
test.skip(!dir, "set E2E_SHOTS_DIR to capture screenshots")

async function prepare(request: APIRequestContext, data: Record<string, unknown>) {
  await request.post("/api/game/reset")
  await request.post("/api/source", { data: { mode: "mock", scenarioId: "still" } })
  const current = await (await request.get("/api/config")).json()
  await request.post("/api/config", { data: { ...current, ...data } })
}

test("capture dashboard states", async ({ page, request }) => {
  await page.setViewportSize({ width: 1280, height: 1000 })
  await prepare(request, {
    gameMode: "B",
    playerCount: 1,
    countdownMs: 100,
    greenMinMs: 60_000,
    greenMaxMs: 60_000,
    seed: 1,
  })
  await page.goto("/")
  await page.getByText("Live", { exact: true }).waitFor()
  await page.screenshot({ path: `${dir}/1-idle-b.png`, fullPage: true })

  await page.getByRole("button", { name: "Start round" }).click()
  await page.getByTestId("green-light").waitFor()
  await page.waitForTimeout(1200)
  await page.screenshot({ path: `${dir}/2-green-b.png`, fullPage: true })

  await page.getByRole("button", { name: "Reset" }).click()
  await page.getByLabel("Source", { exact: true }).selectOption("replay")
  await page.getByLabel("Replay dataset").selectOption("a-violation-then-finish")
  await page.getByRole("button", { name: "Apply recommended config" }).click()
  await page.getByRole("button", { name: "Start round" }).click()
  await page.waitForTimeout(4300) // RED, player 1 eliminated
  await page.screenshot({ path: `${dir}/3-red-a-violation.png`, fullPage: true })
  await page.getByText(/Winner — player 2/).waitFor({ timeout: 15_000 })
  await page.screenshot({ path: `${dir}/4-finished-a.png`, fullPage: true })

  await page.getByRole("button", { name: "Reset" }).click()
  await page.getByLabel("Replay dataset").selectOption("a-walk-to-finish")
  await page.getByRole("button", { name: "Apply recommended config" }).click()
  await page.getByRole("button", { name: "Start round" }).click()
  await page.waitForTimeout(2500) // GREEN: both players are walking
  await page.screenshot({ path: `${dir}/6-walk-green.png`, fullPage: true })
  await page.getByText(/Winner — player 2/).waitFor({ timeout: 15_000 })
  await page.waitForTimeout(800)
  await page.screenshot({ path: `${dir}/7-walk-finished.png`, fullPage: true })

  await page.getByRole("button", { name: "Simulate link loss" }).click()
  await page.getByText("Safe indication active: LINK_DOWN").waitFor()
  await page.screenshot({ path: `${dir}/5-link-loss.png`, fullPage: true })
})
