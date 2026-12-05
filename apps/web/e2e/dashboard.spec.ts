import { expect, test, type APIRequestContext, type Page } from "@playwright/test"

/** Short phases so a whole round takes ~2 s instead of ~10 s. */
const FAST = {
  countdownMs: 100,
  greenMinMs: 400,
  greenMaxMs: 400,
  redGraceMs: 0,
  redMinMs: 1500,
  redMaxMs: 1500,
  seed: 1,
}

async function resetBackend(request: APIRequestContext) {
  await request.post("/api/game/reset")
  const source = await request.post("/api/source", { data: { mode: "mock", scenarioId: "still" } })
  expect(source.ok()).toBeTruthy()
  const current = await (await request.get("/api/config")).json()
  const config = await request.post("/api/config", {
    data: { ...current, gameMode: "B", playerCount: 1, ...FAST },
  })
  expect(config.ok()).toBeTruthy()
}

async function openDashboard(page: Page) {
  await page.goto("/")
  await expect(page.getByText("Live", { exact: true })).toBeVisible()
}

test.beforeEach(async ({ page, request }) => {
  // The interface is Ukrainian by default; these tests assert the English texts.
  await page.addInitScript(() => localStorage.setItem("rlgl.lang", "en"))
  await resetBackend(request)
})

test("the dashboard speaks Ukrainian by default and can switch language", async ({ page }) => {
  // Forget the English default of beforeEach, but only on the first load (a reload keeps the pick).
  await page.addInitScript(() => {
    if (sessionStorage.getItem("fresh")) return
    sessionStorage.setItem("fresh", "1")
    localStorage.removeItem("rlgl.lang")
  })
  await page.goto("/")
  await expect(page.getByText("На зв’язку", { exact: true })).toBeVisible()
  await expect(page.getByRole("button", { name: "Почати раунд" })).toBeEnabled()
  await expect(page.getByText("Очікування", { exact: true })).toBeVisible()
  await page.getByRole("button", { name: "EN", exact: true }).click()
  await expect(page.getByRole("button", { name: "Start round" })).toBeEnabled()
  await page.reload() // the choice is remembered
  await expect(page.getByRole("button", { name: "Start round" })).toBeVisible()
})

test("shows the live state and enabled host controls", async ({ page }) => {
  await openDashboard(page)
  await expect(page.getByText("Source: mock · ready")).toBeVisible()
  await expect(page.getByRole("button", { name: "Start round" })).toBeEnabled()
  await expect(page.getByRole("button", { name: "Stop" })).toBeDisabled()
  await expect(page.getByText("Idle", { exact: true })).toBeVisible()
  await expect(page.getByText("Mock and replayed observations are for engineering")).toBeVisible()
})

test("mock 'move' scenario ends the round with a violation on RED", async ({ page }) => {
  await openDashboard(page)
  await page.getByLabel("Mock scenario").selectOption("move")
  await page.getByRole("button", { name: "Start round" }).click()

  await expect(page.getByText("Violation on RED", { exact: true })).toBeVisible()
  await expect(page.getByText(/Violation: player 1 moved on RED/)).toBeVisible()
  await expect(page.getByTestId("red-light")).toHaveClass(/bg-red-950/)
  await expect(page.getByRole("button", { name: "Start round" })).toBeDisabled()

  await page.getByRole("button", { name: "Reset" }).click()
  await expect(page.getByText("Idle", { exact: true })).toBeVisible()
  await expect(page.getByRole("button", { name: "Start round" })).toBeEnabled()
})

test("a calm mock round shows the lights switching and can be stopped by the host", async ({
  page,
}) => {
  await openDashboard(page)
  await page.getByRole("button", { name: "Start round" }).click()
  await expect(page.getByTestId("green-light")).toHaveClass(/bg-green-500/)
  await expect(page.getByTestId("red-light")).toHaveClass(/bg-red-500/)
  await page.getByRole("button", { name: "Stop" }).click()
  await expect(page.getByText("Stopped by host", { exact: true })).toBeVisible()
})

test("host confirms the finish in mode B only during GREEN", async ({ page, request }) => {
  const current = await (await request.get("/api/config")).json()
  await request.post("/api/config", { data: { ...current, greenMinMs: 6000, greenMaxMs: 6000 } })
  await openDashboard(page)
  const finish = page.getByRole("button", { name: "Confirm finish" })
  await page.getByRole("button", { name: "Start round" }).click()
  await expect(page.getByTestId("green-light")).toHaveClass(/bg-green-500/)
  await expect(finish).toBeEnabled()
  await finish.click()
  await expect(page.getByText("Winner — player 1")).toBeVisible()
})

test("replay dataset: select, apply the recommended config and play it", async ({ page }) => {
  await openDashboard(page)
  await page.getByLabel("Source", { exact: true }).selectOption("replay")
  await expect(page.getByText(/Source: replay · ready/)).toBeVisible()
  await page.getByLabel("Replay dataset").selectOption("b-red-violation")
  await expect(page.getByLabel("Replay dataset")).toHaveValue("b-red-violation")
  await page.getByRole("button", { name: "Apply recommended config" }).click()
  await page.getByRole("button", { name: "Start round" }).click()
  await expect(page.getByText("Violation on RED", { exact: true })).toBeVisible({ timeout: 20_000 })
})

test("mode A: replayed finish drives the virtual controller, then link loss and recovery", async ({
  page,
}) => {
  await openDashboard(page)
  await page.getByLabel("Source", { exact: true }).selectOption("replay")
  await page.getByLabel("Replay dataset").selectOption("a-finish-win")
  await page.getByRole("button", { name: "Apply recommended config" }).click()
  await expect(page.getByText("Mode A", { exact: true })).toBeVisible()
  await page.getByRole("button", { name: "Start round" }).click()

  await expect(page.getByText("Winner — player 2")).toBeVisible({ timeout: 20_000 })
  await expect(page.getByTestId("device-matrix")).toContainText("WINNER 2")
  await expect(page.getByTestId("device-green")).toHaveClass(/bg-green-500/)
  await expect(page.getByTestId("device-speaker")).toContainText("finish fanfare")
  await expect(page.getByText("Player 2", { exact: true })).toBeVisible()

  await page.getByRole("button", { name: "Simulate link loss" }).click()
  await expect(page.getByText("Disconnected", { exact: true })).toBeVisible()
  await expect(page.getByText("Safe indication active: LINK_DOWN")).toBeVisible()
  await expect(page.getByTestId("device-green")).toHaveClass(/bg-green-950/)

  await page.getByRole("button", { name: "Restore link" }).click()
  await expect(page.getByText("Connected", { exact: true })).toBeVisible({ timeout: 15_000 })
})

test("mode B shows that the controller is not used", async ({ page }) => {
  await openDashboard(page)
  await expect(page.getByTestId("device-matrix")).toContainText(/not used in mode B/)
})

test("round timings are validated in the browser and saved on the server", async ({
  page,
  request,
}) => {
  await openDashboard(page)
  const green = page.getByLabel("Green min (s)")
  await green.fill("9")
  await page.getByLabel("Green max (s)").fill("1")
  await page.getByRole("button", { name: "Apply timings" }).click()
  await expect(page.getByText("Green min must not exceed green max")).toBeVisible()

  await green.fill("0.3")
  await page.getByLabel("Green max (s)").fill("0.4")
  await page.getByLabel("Red grace (s)").fill("0.25")
  await page.getByRole("button", { name: "Apply timings" }).click()
  await expect(page.getByRole("button", { name: "Apply timings" })).toBeDisabled()
  const config = await (await request.get("/api/config")).json()
  expect(config).toMatchObject({ greenMinMs: 300, greenMaxMs: 400, redGraceMs: 250 })
})

test("timings are locked while a round runs", async ({ page }) => {
  await openDashboard(page)
  await page.getByRole("button", { name: "Start round" }).click()
  await expect(page.getByLabel("Countdown (s)")).toBeDisabled()
})

test("diagnostics chart and the field view render during a replayed round", async ({ page }) => {
  await openDashboard(page)
  await page.getByLabel("Source", { exact: true }).selectOption("replay")
  await page.getByLabel("Replay dataset").selectOption("a-walk-to-finish")
  await page.getByRole("button", { name: "Apply recommended config" }).click()
  await page.getByRole("button", { name: "Start round" }).click()

  await expect(page.getByTestId("field-canvas")).toBeVisible()
  await expect(page.getByTestId("field-note")).toContainText("Positions come from the source")
  await expect(page.getByTestId("diagnostics-chart")).toHaveClass(/js-plotly-plot/, {
    timeout: 15_000,
  })
  await expect(page.getByText("Winner — player 2")).toBeVisible({ timeout: 20_000 })
  // trace names are the track IDs; one phase band per phase that happened
  await expect(page.getByTestId("diagnostics-chart")).toContainText("track-b")
})

test("a source without positions says so instead of inventing them", async ({ page }) => {
  await openDashboard(page)
  await page.getByRole("button", { name: "Start round" }).click()
  await expect(page.getByTestId("field-note")).toContainText("reports no positions")
})
