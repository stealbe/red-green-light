import { test } from "@playwright/test"

// Manual visual review aid, not part of the regular suite:
//   E2E_SHOTS_DIR=<dir> npm run e2e:landing -- screenshots
const dir = process.env.E2E_SHOTS_DIR
test.skip(!dir, "set E2E_SHOTS_DIR to capture screenshots")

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
  await page.getByRole("button", { name: "Утримуйте, щоб рухатись" }).hover()
  await page.mouse.down()
  await page.waitForTimeout(1800)
  await page.locator("#demo").screenshot({ path: `${dir}/L3-demo-b-moving.png` })
  await page.getByTestId("field-canvas").screenshot({ path: `${dir}/L8-field-b.png` })
  await page.mouse.up()

  // mode A, two players, a long green so that someone can run
  await page.getByLabel("Режим гри").selectOption("A")
  await page.getByLabel("Зелений, мін. (с)").fill("30")
  await page.getByLabel("Зелений, макс. (с)").fill("30")
  await page.getByRole("button", { name: "Застосувати таймінги" }).click()
  await page.getByRole("button", { name: "Почати раунд" }).click()
  await page.getByTestId("green-light").waitFor()
  await page.waitForTimeout(2200)
  await page.getByRole("button", { name: "Утримуйте, щоб рухати гравця 1" }).hover()
  await page.mouse.down()
  await page.waitForTimeout(3500)
  await page.locator("#demo").screenshot({ path: `${dir}/L4-demo-a-running.png` })
  await page.getByTestId("field-canvas").screenshot({ path: `${dir}/L7-field-a.png` })
  await page.mouse.up()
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
