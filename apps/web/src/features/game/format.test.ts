import { describe, expect, it } from "vitest"
import { mockScenarioFromMessage, remainingMs, replayDatasetFromMessage } from "./format"

describe("source message helpers", () => {
  it("reads the mock scenario and falls back to still", () => {
    expect(mockScenarioFromMessage("mock scenario: move")).toBe("move")
    expect(mockScenarioFromMessage(null)).toBe("still")
    expect(mockScenarioFromMessage("something else")).toBe("still")
  })

  it("reads the replay dataset id", () => {
    expect(
      replayDatasetFromMessage(
        "observation replay 'a-finish-win' (scripted); normalized observations, not CSI",
      ),
    ).toBe("a-finish-win")
    expect(replayDatasetFromMessage("mock scenario: still")).toBeNull()
    expect(replayDatasetFromMessage(null)).toBeNull()
  })
})

describe("remainingMs", () => {
  it("clamps at zero and handles missing values", () => {
    expect(remainingMs(3000, 1000)).toBe(2000)
    expect(remainingMs(3000, 4000)).toBe(0)
    expect(remainingMs(null, 1000)).toBeNull()
    expect(remainingMs(3000, null)).toBeNull()
  })
})
