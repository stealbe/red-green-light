import { describe, expect, it } from "vitest"
import {
  formatSeconds,
  mockScenarioFromMessage,
  remainingMs,
  replayDatasetFromMessage,
  splitDeviceMessage,
} from "./format"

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

describe("formatSeconds", () => {
  it("uses the decimal comma and the Ukrainian unit in Ukrainian", () => {
    expect(formatSeconds(1500, "en")).toBe("1.5 s")
    expect(formatSeconds(1500, "uk")).toBe("1,5 с")
    expect(formatSeconds(null, "uk")).toBe("—")
    expect(formatSeconds(-300, "en")).toBe("0.0 s")
  })
})

describe("splitDeviceMessage", () => {
  it("separates the known matrix words from a trailing player id", () => {
    expect(splitDeviceMessage("WINNER 2")).toEqual({ key: "WINNER", rest: " 2" })
    expect(splitDeviceMessage("TIME UP")).toEqual({ key: "TIME_UP", rest: "" })
    expect(splitDeviceMessage("SIGNAL LOST")).toEqual({ key: "SIGNAL_LOST", rest: "" })
    expect(splitDeviceMessage("HELLO")).toEqual({ key: "", rest: "HELLO" })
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
