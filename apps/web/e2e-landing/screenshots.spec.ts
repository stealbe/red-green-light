import { test } from "@playwright/test"

// Manual visual review aid, not part of the regular suite:
//   E2E_SHOTS_DIR=<dir> npm run e2e:landing -- screenshots
const dir = process.env.E2E_SHOTS_DIR
test.skip(!dir, "set E2E_SHOTS_DIR to capture screenshots")

test("capture landing states", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto("./")
  await page.getByText("Live", { exact: true }).waitFor()
  await page.screenshot({ path: `${dir}/L1-top.png` })

  await page.locator("#demo").scrollIntoViewIfNeeded()
  await page.screenshot({ path: `${dir}/L2-demo-idle.png` })

  await page.getByLabel("Game mode").selectOption("A")
  await page.getByLabel("Countdown (s)").fill("0.1")
  await page.getByLabel("Green min (s)").fill("30")
  await page.getByLabel("Green max (s)").fill("30")
  await page.getByRole("button", { name: "Apply timings" }).click()
  await page.getByRole("button", { name: "Start round" }).click()
  await page.getByTestId("green-light").waitFor()
  await page.waitForTimeout(600)
  await page.getByRole("button", { name: "Hold to move player 1" }).hover()
  await page.mouse.down()
  await page.waitForTimeout(1500)
  await page.locator("#demo").screenshot({ path: `${dir}/L3-demo-playing-a.png` })
  await page.mouse.up()

  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto("./")
  await page.screenshot({ path: `${dir}/L4-mobile-top.png` })
})
