import { describe, expect, it } from "vitest"
import type { GameConfig } from "@/types/contracts"
import { parseForm, toForm } from "./timings"

const config: GameConfig = {
  gameMode: "B",
  playerCount: 1,
  sourceMode: "mock",
  countdownMs: 3000,
  greenMinMs: 3000,
  greenMaxMs: 7000,
  redMinMs: 2000,
  redMaxMs: 5000,
  redGraceMs: 500,
  roundTimeoutMs: 60000,
  observationMaxAgeMs: 1000,
  unknownAbortMs: 5000,
  finishZoneId: "finish",
  seed: null,
}

describe("timing form", () => {
  it("shows milliseconds as seconds and parses them back unchanged", () => {
    const form = toForm(config)
    expect(form.greenMinMs).toBe("3")
    expect(form.redGraceMs).toBe("0.5")
    const { values, errors } = parseForm(form)
    expect(errors).toEqual([])
    expect(values).toMatchObject({ countdownMs: 3000, redGraceMs: 500, roundTimeoutMs: 60000 })
  })

  it("accepts a decimal comma and rounds to whole milliseconds", () => {
    const form = { ...toForm(config), redMinMs: "1,2345" }
    expect(parseForm(form).values.redMinMs).toBe(1235)
  })

  it("allows zero only for countdown and grace", () => {
    const zero = { ...toForm(config), countdownMs: "0", redGraceMs: "0" }
    expect(parseForm(zero).errors).toEqual([])
    const bad = { ...toForm(config), greenMinMs: "0", roundTimeoutMs: "-1" }
    const { errors } = parseForm(bad)
    // problems are data: the UI builds the sentence in the current language
    expect(errors).toContainEqual({ kind: "positive", label: "timings.greenMin" })
    expect(errors).toContainEqual({ kind: "positive", label: "timings.roundTimeout" })
  })

  it("rejects non-numbers and inverted ranges", () => {
    const form = { ...toForm(config), countdownMs: "abc", greenMinMs: "9", greenMaxMs: "1" }
    const { errors } = parseForm(form)
    expect(errors).toContainEqual({ kind: "number", label: "timings.countdown" })
    expect(errors).toContainEqual({ kind: "greenRange" })
  })

  it("reports an inverted red range too", () => {
    const { errors } = parseForm({ ...toForm(config), redMinMs: "6", redMaxMs: "2" })
    expect(errors).toContainEqual({ kind: "redRange" })
  })
})
