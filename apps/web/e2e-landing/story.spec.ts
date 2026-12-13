import { expect, test, type Page } from "@playwright/test"

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("rlgl.lang", "en")
    if (!localStorage.getItem("rlgl.quality")) localStorage.setItem("rlgl.quality", "full")
    if (!localStorage.getItem("rlgl.quality.field"))
      localStorage.setItem("rlgl.quality.field", "full")
  })
})

const CHAPTERS = 6

/** Scrolls to the middle of a chapter's slice of the tall product section. */
async function toChapter(page: Page, index: number) {
  // (a string: this test project has no DOM typings)
  await page.evaluate(`(() => {
    const section = document.getElementById("product")
    const top = section.getBoundingClientRect().top + window.scrollY
    const span = section.offsetHeight - window.innerHeight
    window.scrollTo(0, top + ((${index} + 0.5) / ${CHAPTERS}) * span)
  })()`)
}

test("the 3D models load from the page's own origin and stay small", async ({ page }) => {
  const models: { url: string; status: number; bytes: number }[] = []
  page.on("response", async (response) => {
    if (/\.glb(\?|$)/.test(response.url())) {
      models.push({
        url: response.url(),
        status: response.status(),
        bytes: (await response.body()).length,
      })
    }
  })
  await page.goto("./")
  await expect(page.getByTestId("product-canvas")).toBeVisible()
  await expect(page.getByText("Loading the 3D models…")).toBeHidden({ timeout: 30_000 })
  await expect(page.getByTestId("story-notice")).toHaveCount(0)

  expect(models.map((m) => m.url.split("/").pop()).sort()).toEqual(["rlgl_rx.glb", "rlgl_tx.glb"])
  for (const model of models) {
    expect(model.status).toBe(200)
    expect(model.url.startsWith("http://localhost:4173/")).toBe(true)
    expect(model.bytes).toBeLessThan(2_500_000) // compressed: the raw exports were 4 and 7 MB
  }
})

test("the chapters follow the scroll", async ({ page }) => {
  await page.goto("./")
  await expect(page.getByTestId("story-counter")).toHaveText("00 / 05")
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "A traffic light judged by Wi-Fi.",
  )

  const expected = [
    ["light", "Red on top, green below"],
    ["shell", "Printed in layers"],
    ["inside", "One board, three cells, weight low"],
    ["node", "A node on a single cell"],
    ["system", "A radio line across the finish"],
  ] as const
  for (const [i, [id, title]] of expected.entries()) {
    await toChapter(page, i + 1)
    await expect(page.getByTestId("story-counter")).toHaveText(`0${i + 1} / 05`)
    const chapter = page.getByTestId(`chapter-${id}`)
    await expect(chapter).toHaveCSS("opacity", "1")
    await expect(chapter.getByRole("heading", { level: 2 })).toHaveText(title)
  }

  // back to the top: the first chapter again, and the page still has exactly one h1
  await toChapter(page, 0)
  await expect(page.getByTestId("story-counter")).toHaveText("00 / 05")
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1)
})

test("the lights can be switched and the choice is shown", async ({ page }) => {
  await page.goto("./")
  const group = page.getByRole("group", { name: "Lights" })
  await expect(group.getByRole("button", { name: "Cycle" })).toHaveAttribute("aria-pressed", "true")
  for (const name of ["Red", "Green", "Dark"]) {
    await group.getByRole("button", { name }).click()
    await expect(group.getByRole("button", { name })).toHaveAttribute("aria-pressed", "true")
    await expect(group.getByRole("button", { name: "Cycle" })).toHaveAttribute(
      "aria-pressed",
      "false",
    )
  }
})

test("if the models cannot be loaded, pictures stand in and the page says so", async ({ page }) => {
  await page.route("**/models/*.glb", (route) => route.abort())
  await page.goto("./")
  await expect(page.getByTestId("story-notice")).toContainText("could not be loaded")
  await expect(page.getByTestId("product-poster")).toBeVisible()
  await expect(page.getByTestId("product-canvas")).toHaveCount(0)
  // the rest of the page is unaffected
  await expect(page.getByRole("link", { name: "Try the simulation" })).toBeVisible()
  await expect(page.getByTestId("csi-card")).toBeVisible()
})

test("the language switch translates the story", async ({ page }) => {
  await page.goto("./")
  await page.getByRole("button", { name: "UA", exact: true }).click()
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Світлофор, якому суддя — Wi-Fi.",
  )
  await toChapter(page, 2)
  await expect(page.getByTestId("chapter-shell").getByRole("heading", { level: 2 })).toHaveText(
    "Надруковано шарами",
  )
})

test.describe("on a phone", () => {
  test.use({ viewport: { width: 390, height: 844 } })

  test("the story fits the screen and nothing wraps badly", async ({ page }) => {
    await page.goto("./")
    await expect(page.getByTestId("product-canvas")).toBeVisible()
    const counter = await page.getByTestId("story-counter").boundingBox()
    expect(counter!.height).toBeLessThan(20) // "00 / 05" stays on one line
    const overflow = await page.evaluate<number>(
      "document.documentElement.scrollWidth - document.documentElement.clientWidth",
    )
    expect(overflow).toBeLessThanOrEqual(0) // no sideways scrolling
    await toChapter(page, 2)
    await expect(page.getByTestId("chapter-shell")).toHaveCSS("opacity", "1")
    const card = await page.getByTestId("chapter-shell").boundingBox()
    expect(card!.x).toBeGreaterThanOrEqual(0)
    expect(card!.x + card!.width).toBeLessThanOrEqual(390)
  })
})

test("a still picture costs no frames and wakes up when something changes", async ({ page }) => {
  await page.goto("./")
  await expect(page.getByTestId("product-canvas")).toBeVisible()
  await expect(page.getByText("Loading the 3D models…")).toBeHidden({ timeout: 40_000 })
  await page.getByRole("group", { name: "Lights" }).getByRole("button", { name: "Green" }).click()

  // count the draw calls of the WebGL context
  await page.evaluate(`(() => {
    window.__draws = 0
    const proto = WebGL2RenderingContext.prototype
    const original = proto.drawElements
    proto.drawElements = function (...args) { window.__draws++; return original.apply(this, args) }
  })()`)
  const draws = () => page.evaluate<number>("window.__draws")
  // the camera and the lens fade settle, then nothing changes: no frames at all
  await expect
    .poll(
      async () => {
        const start = await draws()
        await page.waitForTimeout(800)
        return (await draws()) - start
      },
      { timeout: 30_000 },
    )
    .toBe(0)
  const before = await draws()
  await page.waitForTimeout(1500)
  expect((await draws()) - before).toBe(0)

  // ...and it wakes up when something changes
  await page.getByRole("group", { name: "Lights" }).getByRole("button", { name: "Red" }).click()
  await expect.poll(draws, { timeout: 15_000 }).toBeGreaterThan(before)
})
