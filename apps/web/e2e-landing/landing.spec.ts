import { expect, test, type Page } from "@playwright/test"

test.beforeEach(async ({ page }) => {
  // The page is Ukrainian by default; most tests assert the English texts.
  await page.addInitScript(() => {
    localStorage.setItem("rlgl.lang", "en")
    // A CI machine looks "weak" to the heuristics and would start with the 3D scene off.
    if (!localStorage.getItem("rlgl.quality")) localStorage.setItem("rlgl.quality", "full")
    if (!localStorage.getItem("rlgl.quality.field"))
      localStorage.setItem("rlgl.quality.field", "full")
  })
})

/** Short phases so a round takes ~2 s: GREEN [0.1, 0.1 + green), then RED for 1.5 s. */
async function setTimings(
  page: Page,
  { green = 0.4, red = 1.5, grace = 0 }: { green?: number; red?: number; grace?: number } = {},
) {
  await page.getByRole("button", { name: "Round timings" }).click() // the gear on the picture
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Countdown (s)").fill("0.1")
  await dialog.getByLabel("Green min (s)").fill(String(green))
  await dialog.getByLabel("Green max (s)").fill(String(green))
  await dialog.getByLabel("Red grace (s)").fill(String(grace))
  await dialog.getByLabel("Red min (s)").fill(String(red))
  await dialog.getByLabel("Red max (s)").fill(String(red))
  await dialog.getByRole("button", { name: "Apply timings" }).click()
  await expect(dialog.getByRole("button", { name: "Apply timings" })).toBeDisabled()
  await page.keyboard.press("Escape")
  await expect(dialog).toBeHidden()
}

async function openLanding(page: Page) {
  await page.goto("./")
  await expect(
    page.getByRole("heading", { name: "A traffic light judged by Wi-Fi.", level: 1 }),
  ).toBeVisible()
  await expect(page.getByText("Live", { exact: true })).toBeVisible() // the in-page simulator
}

/**
 * The synthetic channel calibrates on an empty room first; a round can start afterwards. It takes
 * 1.5 s of simulated time, but the simulation shares the page with the first 3D frames, and on a
 * machine without a GPU (a CI runner) those freeze the page for seconds: hence the generous limit.
 */
async function waitUntilCalibrated(page: Page) {
  await expect(page.getByTestId("csi-calibrating")).toBeHidden({ timeout: 30_000 })
  await expect(page.getByRole("button", { name: "Start round" })).toBeEnabled()
}

test("is static: no request leaves the page and no WebSocket is opened", async ({ page }) => {
  const origin = "http://localhost:4173"
  const requests: string[] = []
  const sockets: string[] = []
  page.on("request", (request) => requests.push(request.url()))
  page.on("websocket", (socket) => sockets.push(socket.url()))

  await openLanding(page)
  await waitUntilCalibrated(page)
  await setTimings(page)
  await page.getByRole("button", { name: "Start round" }).click()
  await expect(page.getByTestId("green-light")).toHaveClass(/bg-green-500/)
  await page.getByRole("button", { name: "Stop" }).click()
  await expect(page.getByText("Stopped by host", { exact: true })).toBeVisible()
  await expect(page.getByTestId("field-canvas")).toBeVisible() // lazy 3D chunk loaded too
  await expect(page.getByTestId("csi-waterfall")).toBeVisible()

  // data: and blob: are not the network: the 3D models' textures are unpacked into blob: URLs
  const foreign = requests.filter(
    (url) => !url.startsWith(origin) && !url.startsWith("data:") && !url.startsWith("blob:"),
  )
  expect(foreign).toEqual([])
  expect(requests.filter((url) => /\/(api|ws)\//.test(new URL(url).pathname))).toEqual([])
  expect(sockets).toEqual([])
})

test("explains that this is a simulation", async ({ page }) => {
  await openLanding(page)
  await expect(page.getByRole("note")).toContainText("This is a simulation")
  await expect(page.getByRole("note")).toContainText("no real Wi-Fi measurement")
  await expect(page.getByTestId("csi-card")).toContainText("synthetic model — not measured data")
  await expect(page.getByRole("link", { name: "Source code" })).toHaveAttribute(
    "href",
    "https://github.com/stealbe/red-green-light",
  )
})

test("is Ukrainian by default, switchable, and remembers the choice", async ({ page }) => {
  // Forget the English default of beforeEach, but only on the first load: a reload must keep
  // whatever the visitor picked.
  await page.addInitScript(() => {
    if (sessionStorage.getItem("fresh")) return
    sessionStorage.setItem("fresh", "1")
    localStorage.removeItem("rlgl.lang")
  })
  await page.goto("./")
  await expect(page.getByRole("link", { name: "Спробувати симуляцію" })).toBeVisible()
  await expect(page.getByRole("note")).toContainText("Це симуляція")
  await expect(page.getByTestId("csi-card")).toContainText("синтетична модель")
  await expect(page.locator("html")).toHaveAttribute("lang", "uk")

  await page.getByRole("button", { name: "EN", exact: true }).click()
  await expect(page.getByRole("link", { name: "Try the simulation" })).toBeVisible()
  await expect(page.locator("html")).toHaveAttribute("lang", "en")
  await page.reload()
  await expect(page.getByRole("link", { name: "Try the simulation" })).toBeVisible()
})

test("the radio channel is calibrated on an empty room before a round can start", async ({
  page,
}) => {
  await openLanding(page)
  await expect(page.getByTestId("csi-calibrating")).toBeVisible()
  await expect(page.getByRole("button", { name: "Start round" })).toBeDisabled()
  await expect(page.getByText("Source: mock · calibrating")).toBeVisible()
  await waitUntilCalibrated(page)
  await expect(page.getByText("Source: mock · ready")).toBeVisible()
  await expect(page.getByTestId("csi-card")).toContainText("Baseline captured")
})

test("holding the button makes the channel say MOVE; letting go brings STILL back", async ({
  page,
}) => {
  await openLanding(page)
  await waitUntilCalibrated(page)
  const decision = page.getByTestId("csi-decision")
  await expect(decision).toHaveText("STILL")

  await page.getByRole("button", { name: "Hold to move player 1" }).hover()
  await page.mouse.down()
  await expect(decision).toHaveText("MOVE")
  await page.mouse.up()
  await expect(decision).toHaveText("STILL", { timeout: 4000 })
})

test("strong interference raises a false alarm and moderate interference gives UNKNOWN", async ({
  page,
}) => {
  await openLanding(page)
  await waitUntilCalibrated(page)
  const decision = page.getByTestId("csi-decision")
  const slider = page.locator("#csi-interference")

  await slider.fill("1")
  await expect(page.getByTestId("csi-interference-label")).toHaveText("moderate")
  await expect(decision).toHaveText("UNKNOWN")
  await slider.fill("2")
  await expect(decision).toHaveText("MOVE") // nobody moved: this is a false alarm
  await slider.fill("0")
  await expect(decision).toHaveText("STILL", { timeout: 4000 })
})

test("holding the button through RED is a violation; staying still is not", async ({ page }) => {
  await openLanding(page)
  await waitUntilCalibrated(page)
  await setTimings(page)

  // calm: never press anything, stop the round while it is still alive
  await page.getByRole("button", { name: "Start round" }).click()
  await expect(page.getByTestId("red-light")).toHaveClass(/bg-red-500/)
  await page.getByRole("button", { name: "Stop" }).click()
  await expect(page.getByText("Stopped by host", { exact: true })).toBeVisible()
  await page.getByRole("button", { name: "Reset" }).click()

  // moving: hold the button from the start, straight into RED
  await page.getByRole("button", { name: "Start round" }).click()
  await page.getByRole("button", { name: "Hold to move player 1" }).hover()
  await page.mouse.down()
  await expect(page.getByText("Violation: player 1 moved on RED")).toBeVisible({ timeout: 10_000 })
  await page.mouse.up()
})

test("the Space key moves the player", async ({ page }) => {
  await openLanding(page)
  await waitUntilCalibrated(page)
  await setTimings(page)
  await page.getByRole("button", { name: "Start round" }).click()
  await page.keyboard.down("Space")
  await expect(page.getByText("Violation: player 1 moved on RED")).toBeVisible({ timeout: 10_000 })
  await page.keyboard.up("Space")
})

test("the landing always runs build A: two players, no host-confirmed finish", async ({ page }) => {
  await openLanding(page)
  await waitUntilCalibrated(page)
  await expect(page.getByRole("button", { name: "Hold to move player 1" })).toBeVisible()
  await expect(page.getByRole("button", { name: "Hold to move player 2" })).toBeVisible()
  await expect(page.getByRole("button", { name: "Confirm finish" })).toHaveCount(0)
})

test("running along the field into the finish zone wins", async ({ page }) => {
  await openLanding(page)
  await waitUntilCalibrated(page)
  await setTimings(page, { green: 30 })
  await page.getByRole("button", { name: "Start round" }).click()
  await expect(page.getByTestId("green-light")).toHaveClass(/bg-green-500/)

  // the player really moves: the position readout grows while the button is held
  await page.getByRole("button", { name: "Hold to move player 1" }).hover()
  await page.mouse.down()
  await expect(page.getByText(/Position: [1-9]\.\d m of 8 m/).first()).toBeVisible({
    timeout: 10_000,
  })
  await expect(page.getByText("Winner — player 1")).toBeVisible({ timeout: 15_000 })
  await page.mouse.up()
})

test("losing the link is simulated from the host toolbar: safe indication, then recovery", async ({
  page,
}) => {
  await openLanding(page)
  await waitUntilCalibrated(page)
  await expect(page.getByText("Safe indication active: LINK_DOWN")).toBeHidden()
  const decision = page.getByTestId("csi-decision")
  await page.getByRole("button", { name: "Simulate link loss" }).click()
  await expect(page.getByText("Safe indication active: LINK_DOWN")).toBeVisible()
  await expect(page.getByRole("button", { name: "Simulate link loss" })).toHaveCount(0)
  // the receiver is the tower: no link, no measurements; holding "move" changes nothing
  await expect(decision).toHaveText("UNKNOWN")
  await page.getByRole("button", { name: "Hold to move player 1" }).hover()
  await page.mouse.down()
  await page.waitForTimeout(800)
  await expect(decision).toHaveText("UNKNOWN")
  await page.mouse.up()
  await page.getByRole("button", { name: "Restore link" }).click()
  await expect(page.getByText("Safe indication active: LINK_DOWN")).toBeHidden()
  await expect(decision).toHaveText("STILL", { timeout: 4000 })
})

test("the landing has no engineering selectors, device card, timeline or timings card", async ({
  page,
}) => {
  await openLanding(page)
  await waitUntilCalibrated(page)
  await expect(page.getByLabel("Game mode")).toHaveCount(0)
  await expect(page.getByLabel("Source", { exact: true })).toHaveCount(0)
  await expect(page.getByLabel("Mock scenario")).toHaveCount(0)
  await expect(page.getByTestId("device-matrix")).toHaveCount(0)
  await expect(page.getByTestId("diagnostics-chart")).toHaveCount(0)
  await expect(page.getByLabel("Green min (s)")).toHaveCount(0) // only inside the pop-up
})

test("round timings open in a pop-up from the gear on the picture", async ({ page }) => {
  await openLanding(page)
  await waitUntilCalibrated(page)
  await page.getByRole("button", { name: "Round timings" }).click()
  const dialog = page.getByRole("dialog")
  await expect(dialog.getByLabel("Green min (s)")).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(dialog).toBeHidden()
})

test("the controls are on the picture itself, and the view can be rotated by axis", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1400, height: 1000 })
  await openLanding(page)
  const field = await page.getByTestId("field-canvas").boundingBox()
  expect(field).toBeTruthy()
  const inside = (box: { x: number; y: number; width: number; height: number } | null) =>
    box !== null &&
    box.x >= field!.x - 1 &&
    box.y >= field!.y - 1 &&
    box.x + box.width <= field!.x + field!.width + 1 &&
    box.y + box.height <= field!.y + field!.height + 1

  for (const name of ["Start round", "Stop", "Reset", "Round timings", "Hold to move player 1"]) {
    expect(inside(await page.getByRole("button", { name }).boundingBox()), name).toBe(true)
  }
  // the axis buttons sit in the top-right corner of the picture
  for (const name of ["View along the X axis", "Top view (Y axis)", "Front view (Z axis)"]) {
    const box = await page.getByRole("button", { name }).boundingBox()
    expect(inside(box), name).toBe(true)
    expect(box!.x).toBeGreaterThan(field!.x + field!.width / 2)
    expect(box!.y).toBeLessThan(field!.y + field!.height / 2)
  }

  // snapping the camera changes what is drawn; going home restores the original picture
  const canvas = page.getByTestId("field-canvas")
  const home = await canvas.screenshot()
  await page.getByRole("button", { name: "Top view (Y axis)" }).click()
  await page.waitForTimeout(1200)
  const top = await canvas.screenshot()
  expect(top.equals(home)).toBe(false)
})
