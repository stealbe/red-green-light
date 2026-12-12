import { describe, expect, it } from "vitest"
import { FrameGaps, FrameWatch, SLOW_MS, defaultQuality, downgrade } from "./quality"

describe("FrameGaps", () => {
  it("times only frames drawn one right after the other", () => {
    const gaps = new FrameGaps(0)
    expect(gaps.draw(0)).toBeNull() // nothing before it
    expect(gaps.draw(25)).toBe(25)
    gaps.pause() // the scroll stopped: the picture is still for a while
    expect(gaps.draw(325)).toBeNull() // 300 ms later, but that was a pause, not a slow frame
    expect(gaps.draw(350)).toBe(25)
  })

  it("leaves the first frames out (shaders, textures)", () => {
    const gaps = new FrameGaps(3)
    expect([0, 300, 600, 625, 650].map((t) => gaps.draw(t))).toEqual([null, null, null, 25, 25])
  })

  it("someone scrolling in short bursts on a fast device is never judged slow", () => {
    const gaps = new FrameGaps()
    const watch = new FrameWatch(SLOW_MS.full, 10)
    let t = 0
    let slow = false
    for (let burst = 0; burst < 50; burst++) {
      for (let f = 0; f < 6; f++) {
        const gap = gaps.draw((t += 25))
        if (gap !== null) slow ||= watch.push(gap)
      }
      gaps.pause()
      t += 250 // a pause between two flicks of the wheel
    }
    expect(slow).toBe(false)
  })

  it("a device that really draws at 10 frames a second is", () => {
    const gaps = new FrameGaps()
    const watch = new FrameWatch(SLOW_MS.full, 10)
    let slow = false
    for (let f = 0; f < 60; f++) {
      const gap = gaps.draw(f * 100)
      if (gap !== null) slow ||= watch.push(gap)
    }
    expect(slow).toBe(true)
  })
})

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
