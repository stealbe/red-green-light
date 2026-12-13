import { test } from "@playwright/test"

// Manual visual review aid, not part of the regular suite:
//   E2E_SHOTS_DIR=<dir> npm run e2e:landing -- screenshots
const dir = process.env.E2E_SHOTS_DIR
test.skip(!dir, "set E2E_SHOTS_DIR to capture screenshots")

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("rlgl.quality", "full")
    localStorage.setItem("rlgl.quality.field", "full")
  })
})

test("capture landing states", async ({ page }) => {
  await page.setViewportSize({ width: 1400, height: 1000 })
  await page.goto("./")
  await page.locator("#demo").scrollIntoViewIfNeeded()
  await page.waitForTimeout(500)
  await page.screenshot({ path: `${dir}/L1-demo-calibrating.png`, fullPage: false })

  await page.getByTestId("csi-calibrating").waitFor({ state: "detached", timeout: 8000 })
  await page.waitForTimeout(1500)
  await page.locator("#demo").screenshot({ path: `${dir}/L2-demo-idle.png` })

  // mode B: hold the button, the channel lights up
  await page.getByRole("button", { name: "Утримуйте, щоб рухати гравця 1" }).hover()
  await page.mouse.down()
  await page.waitForTimeout(1800)
  await page.locator("#demo").screenshot({ path: `${dir}/L3-demo-b-moving.png` })
  await page.getByTestId("field-canvas").screenshot({ path: `${dir}/L8-field-b.png` })
  await page.mouse.up()

  // the axis views and the settings pop-up
  const field = page.locator("#demo").locator("[data-testid=field-canvas]")
  for (const [name, file] of [
    ["Вигляд зверху (вісь Y)", "L9-view-y"],
    ["Вигляд уздовж осі X", "L10-view-x"],
    ["Вигляд спереду (вісь Z)", "L11-view-z"],
  ] as const) {
    await page.getByRole("button", { name }).click()
    await page.waitForTimeout(1300)
    await field.screenshot({ path: `${dir}/${file}.png` })
  }
  await page.getByRole("button", { name: "Вигляд за замовчуванням" }).click()
  await page.waitForTimeout(1300)
  await page.getByRole("button", { name: "Таймінги раунду" }).click()
  await page.waitForTimeout(300)
  await page.screenshot({ path: `${dir}/L12-settings.png` })
  await page.keyboard.press("Escape")
})

test("capture the English page and interference", async ({ page }) => {
  await page.setViewportSize({ width: 1400, height: 1000 })
  await page.goto("./")
  await page.getByRole("button", { name: "EN", exact: true }).first().click()
  await page.getByTestId("csi-calibrating").waitFor({ state: "detached", timeout: 8000 })
  await page.locator("#csi-interference").fill("2")
  await page.waitForTimeout(2200)
  await page.getByTestId("csi-card").screenshot({ path: `${dir}/L5-csi-interference-en.png` })
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto("./")
  await page.screenshot({ path: `${dir}/L6-mobile-top.png` })
})
