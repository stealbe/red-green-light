import { describe, expect, it } from "vitest"
import { FrameWatch, SLOW_MS, defaultQuality, downgrade } from "./quality"

describe("defaultQuality", () => {
  it("gives a capable desktop the full scene", () => {
    expect(defaultQuality({ cores: 8, memoryGb: 8 })).toBe("full")
    expect(defaultQuality({})).toBe("full") // nothing is known: do not assume the worst
  })

  it("starts a modest device or a phone in economy mode", () => {
    expect(defaultQuality({ cores: 4, memoryGb: 8 })).toBe("lite")
    expect(defaultQuality({ cores: 8, memoryGb: 4 })).toBe("lite")
    expect(defaultQuality({ cores: 8, memoryGb: 8, coarsePointer: true })).toBe("lite")
  })

  it("leaves the scene off on a weak device, in data-saver mode or with reduced motion", () => {
    expect(defaultQuality({ cores: 2 })).toBe("off")
    expect(defaultQuality({ memoryGb: 2 })).toBe("off")
    expect(defaultQuality({ cores: 8, saveData: true })).toBe("off")
    expect(defaultQuality({ cores: 8, reducedMotion: true })).toBe("off")
  })
})

describe("downgrade", () => {
  it("steps full -> lite -> off and stops there", () => {
    expect(downgrade("full")).toBe("lite")
    expect(downgrade("lite")).toBe("off")
    expect(downgrade("off")).toBeNull()
  })
})

describe("FrameWatch", () => {
  it("stays quiet while frames come fast enough", () => {
    const watch = new FrameWatch(SLOW_MS.full, 10)
    const verdicts = Array.from({ length: 30 }, () => watch.push(1000 / 40))
    expect(verdicts.some(Boolean)).toBe(false)
  })

  it("reports once per window of slow frames", () => {
    const watch = new FrameWatch(SLOW_MS.full, 10)
    const verdicts = Array.from({ length: 20 }, () => watch.push(120))
    expect(verdicts.filter(Boolean)).toHaveLength(2)
    expect(verdicts[9]).toBe(true)
  })

  it("ignores long gaps: a hidden tab or a scrolled-away scene is not slowness", () => {
    const watch = new FrameWatch(SLOW_MS.full, 10)
    const verdicts = Array.from({ length: 40 }, () => watch.push(5000))
    expect(verdicts.some(Boolean)).toBe(false)
  })

  it("the economy mode tolerates a lower frame rate than full", () => {
    expect(SLOW_MS.lite).toBeGreaterThan(SLOW_MS.full)
    const lite = new FrameWatch(SLOW_MS.lite, 10)
    expect(Array.from({ length: 10 }, () => lite.push(70)).some(Boolean)).toBe(false)
    const full = new FrameWatch(SLOW_MS.full, 10)
    expect(Array.from({ length: 10 }, () => full.push(70)).some(Boolean)).toBe(true)
  })
})
