import { expect, test, type Page } from "@playwright/test"

/** Short phases so a round takes ~2 s: GREEN [0.1, 0.1 + green), then RED for 1.5 s. */
async function setTimings(
  page: Page,
  { green = 0.4, red = 1.5 }: { green?: number; red?: number } = {},
) {
  await page.getByLabel("Countdown (s)").fill("0.1")
  await page.getByLabel("Green min (s)").fill(String(green))
  await page.getByLabel("Green max (s)").fill(String(green))
  await page.getByLabel("Red grace (s)").fill("0")
  await page.getByLabel("Red min (s)").fill(String(red))
  await page.getByLabel("Red max (s)").fill(String(red))
  await page.getByRole("button", { name: "Apply timings" }).click()
  await expect(page.getByRole("button", { name: "Apply timings" })).toBeDisabled()
}

async function openLanding(page: Page) {
  await page.goto("./")
  await expect(
    page.getByRole("heading", { name: "RED LIGHT / GREEN LIGHT", level: 1 }),
  ).toBeVisible()
  await expect(page.getByText("Live", { exact: true })).toBeVisible() // the in-page simulator
}

test("is static: no request leaves the page and no WebSocket is opened", async ({ page }) => {
  const origin = "http://localhost:4173"
  const requests: string[] = []
  const sockets: string[] = []
  page.on("request", (request) => requests.push(request.url()))
  page.on("websocket", (socket) => sockets.push(socket.url()))

  await openLanding(page)
  await setTimings(page)
  await page.getByRole("button", { name: "Start round" }).click()
  await expect(page.getByTestId("green-light")).toHaveClass(/bg-green-500/)
  await page.getByRole("button", { name: "Stop" }).click()
  await expect(page.getByText("Stopped by host")).toBeVisible()
  await expect(page.getByTestId("field-canvas")).toBeVisible() // lazy 3D chunk loaded too

  const foreign = requests.filter((url) => !url.startsWith(origin) && !url.startsWith("data:"))
  expect(foreign).toEqual([])
  expect(requests.filter((url) => /\/(api|ws)\//.test(new URL(url).pathname))).toEqual([])
  expect(sockets).toEqual([])
})

test("explains that this is a simulation", async ({ page }) => {
  await openLanding(page)
  await expect(page.getByRole("note")).toContainText("This is a simulation")
  await expect(page.getByRole("note")).toContainText("no real Wi-Fi measurement")
  await expect(page.getByRole("link", { name: "Source code" })).toHaveAttribute(
    "href",
    "https://github.com/stealbe/red-green-light",
  )
})

test("holding the button through RED is a violation; staying still is not", async ({ page }) => {
  await openLanding(page)
  await setTimings(page)

  // calm: never press anything, stop the round while it is still alive
  await page.getByRole("button", { name: "Start round" }).click()
  await expect(page.getByTestId("red-light")).toHaveClass(/bg-red-500/)
  await page.getByRole("button", { name: "Stop" }).click()
  await expect(page.getByText("Stopped by host")).toBeVisible()
  await page.getByRole("button", { name: "Reset" }).click()

  // moving: hold the button from the start, straight into RED
  await page.getByRole("button", { name: "Start round" }).click()
  const hold = page.getByRole("button", { name: "Hold to MOVE" })
  await hold.hover()
  await page.mouse.down()
  await expect(page.getByText("Violation on RED")).toBeVisible({ timeout: 10_000 })
  await page.mouse.up()
})

test("the Space key moves the player", async ({ page }) => {
  await openLanding(page)
  await setTimings(page)
  await page.getByRole("button", { name: "Start round" }).click()
  await page.keyboard.down("Space")
  await expect(page.getByText("Violation on RED")).toBeVisible({ timeout: 10_000 })
  await page.keyboard.up("Space")
})

test("mode B: the host confirms the finish during GREEN", async ({ page }) => {
  await openLanding(page)
  await setTimings(page, { green: 6 })
  await page.getByRole("button", { name: "Start round" }).click()
  await expect(page.getByTestId("green-light")).toHaveClass(/bg-green-500/)
  await page.getByRole("button", { name: "Confirm finish" }).click()
  await expect(page.getByText("Winner — player 1")).toBeVisible()
})

test("mode A: stepping into the finish wins, and the virtual traffic light shows it", async ({
  page,
}) => {
  await openLanding(page)
  await page.getByLabel("Game mode").selectOption("A")
  await expect(page.getByLabel("Players")).toHaveValue("2")
  await setTimings(page, { green: 6 })
  await page.getByRole("button", { name: "Start round" }).click()
  await expect(page.getByTestId("green-light")).toHaveClass(/bg-green-500/)
  await page.getByRole("button", { name: "Step into the finish" }).first().click()
  await expect(page.getByText("Winner — player 1")).toBeVisible()
  await expect(page.getByTestId("device-matrix")).toContainText("WINNER 1")
  await expect(page.getByTestId("device-speaker")).toContainText("finish fanfare")
})

test("scripted replay plays the shipped scenario with positions", async ({ page }) => {
  await openLanding(page)
  await page.getByLabel("Source", { exact: true }).selectOption("replay")
  await page.getByLabel("Replay dataset").selectOption("a-walk-to-finish")
  await page.getByRole("button", { name: "Apply recommended config" }).click()
  await page.getByRole("button", { name: "Start round" }).click()
  await expect(page.getByTestId("field-note")).toContainText("Positions come from the source")
  await expect(page.getByText("Winner — player 2")).toBeVisible({ timeout: 20_000 })
})

test("link loss on the virtual controller shows the safe state and recovers", async ({ page }) => {
  await openLanding(page)
  await page.getByLabel("Game mode").selectOption("A")
  await setTimings(page, { green: 6 })
  await page.getByRole("button", { name: "Start round" }).click()
  await expect(page.getByTestId("device-green")).toHaveClass(/bg-green-500/)
  await page.getByRole("button", { name: "Simulate link loss" }).click()
  await expect(page.getByText("Safe indication active: LINK_DOWN")).toBeVisible()
  await expect(page.getByTestId("device-green")).toHaveClass(/bg-green-950/)
  await page.getByRole("button", { name: "Restore link" }).click()
  await expect(page.getByTestId("device-green")).toHaveClass(/bg-green-500/)
})
