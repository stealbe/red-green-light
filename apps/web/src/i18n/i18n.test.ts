import { describe, expect, it } from "vitest"
import { en } from "./en"
import { hasKey, translate } from "./index"
import { uk } from "./uk"

const placeholders = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort()

describe("dictionaries", () => {
  const keys = Object.keys(en) as (keyof typeof en)[]

  it("have the same keys (the compiler also enforces it)", () => {
    expect(Object.keys(uk).sort()).toEqual([...keys].sort())
  })

  it("use the same placeholders in both languages", () => {
    for (const key of keys) {
      expect(placeholders(uk[key]), key).toEqual(placeholders(en[key]))
    }
  })

  it("have no empty strings", () => {
    for (const key of keys) {
      expect(en[key].trim(), `en ${key}`).not.toBe("")
      expect(uk[key].trim(), `uk ${key}`).not.toBe("")
    }
  })

  it("are really translated (no key left as English text in Ukrainian)", () => {
    // Legitimately identical: language chips, technology names, pure placeholders.
    const same = new Set([
      "lang.en",
      "lang.uk",
      "csi.linkOption",
      "csi.pipeline.decisionValue",
      "csi.pipeline.gameValue",
      "landing.stack.frontendText",
      "landing.stack.vizText",
    ])
    const untranslated = keys.filter(
      (key) => en[key] === uk[key] && !same.has(key) && /[A-Za-z]{4}/.test(en[key]),
    )
    expect(untranslated).toEqual([])
  })
})

describe("translate", () => {
  it("fills placeholders and leaves unknown ones visible", () => {
    expect(translate("en", "players.player", { id: 3 })).toBe("Player 3")
    expect(translate("uk", "players.player", { id: 3 })).toBe("Гравець 3")
    expect(translate("en", "players.player")).toBe("Player {id}")
    expect(translate("en", "players.player", { other: 1 })).toBe("Player {id}")
  })

  it("knows its keys", () => {
    expect(hasKey("error.INVALID_PHASE")).toBe(true)
    expect(hasKey("error.NOPE")).toBe(false)
  })
})
