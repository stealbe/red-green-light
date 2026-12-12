import { expect, test } from "@playwright/test"

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("rlgl.lang", "en"))
})

test("a weak device starts with the 3D scene off, warned, and the demo still works", async ({
  page,
}) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "hardwareConcurrency", { get: () => 2 })
  })
  await page.goto("./")
  await expect(page.getByTestId("field-off")).toBeVisible()
  await expect(page.getByTestId("field-canvas")).toHaveCount(0) // no WebGL context at all
  await expect(page.getByTestId("quality-bar")).toContainText("drains the battery")

  // the product story stands on pictures instead of the 3D models, and offers to turn them on
  await expect(page.getByTestId("product-canvas")).toHaveCount(0)
  await expect(page.getByTestId("product-poster")).toBeVisible()
  await expect(page.getByTestId("story-enable-3d")).toBeVisible()

  // everything except the 3D picture keeps working
  await expect(page.getByTestId("csi-calibrating")).toBeHidden({ timeout: 10_000 })
  await page.getByRole("button", { name: "Start round" }).click()
  await expect(page.getByTestId("green-light")).toHaveClass(/bg-green-500/)
  await page.getByRole("button", { name: "Stop" }).click()

  // the visitor can opt in (economy mode first)
  await page.getByRole("button", { name: "Turn on the 3D scene (Economy)" }).click()
  await expect(page.getByTestId("field-canvas")).toBeVisible()
  await expect(
    page.getByTestId("quality-bar").getByRole("button", { name: "Economy" }),
  ).toHaveAttribute("aria-pressed", "true")
  // the product story has a switch of its own
  await expect(page.getByTestId("product-canvas")).toHaveCount(0)
  await page.getByTestId("story-enable-3d").click()
  await expect(page.getByTestId("product-canvas")).toBeVisible()
})

test("on a capable device the simulator still starts with its 3D off; the story does not", async ({
  page,
}) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "hardwareConcurrency", { get: () => 16 })
    Object.defineProperty(navigator, "deviceMemory", { get: () => 16 })
  })
  await page.goto("./")
  await expect(page.getByTestId("field-off")).toBeVisible()
  await expect(page.getByTestId("field-canvas")).toHaveCount(0)
  await expect(
    page.getByTestId("quality-bar").getByRole("button", { name: "Off" }),
  ).toHaveAttribute("aria-pressed", "true")
  await expect(page.getByTestId("story-enable-3d")).toHaveCount(0) // the story is not off
  await expect(page.getByRole("button", { name: "Start round" })).toBeVisible()
})

test("the quality switch changes the scene and the choice is remembered", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("rlgl.quality.field", "full"))
  await page.goto("./")
  await expect(page.getByTestId("field-canvas")).toBeVisible()
  await expect(
    page.getByTestId("quality-bar").getByRole("button", { name: "Full" }),
  ).toHaveAttribute("aria-pressed", "true")

  await page.getByTestId("quality-bar").getByRole("button", { name: "Economy" }).click()
  await expect(page.getByTestId("field-canvas")).toBeVisible()
  await page.getByTestId("quality-bar").getByRole("button", { name: "Off" }).click()
  await expect(page.getByTestId("field-off")).toBeVisible()
  await expect(page.getByTestId("field-canvas")).toHaveCount(0)

  // the host controls stay on the (now empty) picture
  await expect(page.getByRole("button", { name: "Start round" })).toBeVisible()
  await expect(page.getByRole("button", { name: "Hold to move player 1" })).toBeVisible()

  expect(await page.evaluate(() => localStorage.getItem("rlgl.quality.field"))).toBe("off")
})

test("the URL can force a quality (for sharing and tests)", async ({ page }) => {
  await page.goto("./?field=lite")
  await expect(
    page.getByTestId("quality-bar").getByRole("button", { name: "Economy" }),
  ).toHaveAttribute("aria-pressed", "true")
})

test("the scene stops rendering while it is scrolled out of view", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("rlgl.quality", "full")
    localStorage.setItem("rlgl.quality.field", "full")
  })
  await page.goto("./")
  await page.locator("#demo").scrollIntoViewIfNeeded()
  const canvas = page.getByTestId("field-canvas")
  await expect(canvas).toBeVisible()

  // count how often the canvas content changes by sampling the draw calls on the WebGL context
  await page.evaluate(() => {
    type Gl = { prototype: { drawElements: (...args: unknown[]) => unknown } }
    const root = globalThis as unknown as { __draws: number; WebGL2RenderingContext: Gl }
    root.__draws = 0
    const proto = root.WebGL2RenderingContext.prototype
    const original = proto.drawElements
    proto.drawElements = function (this: unknown, ...args: unknown[]) {
      root.__draws++
      return original.apply(this, args)
    }
  })
  const draws = () => page.evaluate(() => (globalThis as unknown as { __draws: number }).__draws)
  await page.waitForTimeout(1500)
  expect(await draws()).toBeGreaterThan(0) // visible: it renders

  // Neither 3D picture is on screen in the "What's inside" section: the product story (a
  // sticky stage) is above, the demo field is above too.
  await page.evaluate("document.getElementById('inside').scrollIntoView()")
  // Frames that were already queued may still land (software GL is slow): wait until the drawing
  // dies down, then require that it stays dead.
  await expect
    .poll(
      async () => {
        const start = await draws()
        await page.waitForTimeout(700)
        return (await draws()) - start
      },
      { timeout: 15_000 },
    )
    .toBe(0)
  const before = await draws()
  await page.waitForTimeout(1500)
  expect((await draws()) - before).toBe(0) // out of view: not a single draw call
})
