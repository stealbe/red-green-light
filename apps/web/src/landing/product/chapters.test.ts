import { describe, expect, it } from "vitest"
import { hasKey, translate, type MessageKey } from "@/i18n"
import {
  CHAPTERS,
  CHAPTER_COUNT,
  GREEN_SECONDS,
  RED_SECONDS,
  RX_PARTS,
  chapterAt,
  cycleState,
  lensTargets,
  lightState,
  partProgress,
  screwScale,
  stageAt,
  stageSettled,
} from "./chapters"
import { POSTERS } from "./models"

const centre = (index: number) => (index + 0.5) / CHAPTER_COUNT

describe("chapterAt", () => {
  it("gives every chapter an equal slice of the scroll and clamps outside it", () => {
    expect(chapterAt(0)).toBe(0)
    expect(chapterAt(0.999)).toBe(CHAPTER_COUNT - 1)
    expect(chapterAt(1)).toBe(CHAPTER_COUNT - 1)
    expect(chapterAt(-3)).toBe(0)
    expect(chapterAt(7)).toBe(CHAPTER_COUNT - 1)
    for (let i = 0; i < CHAPTER_COUNT; i++) expect(chapterAt(centre(i))).toBe(i)
  })
})

describe("stageAt", () => {
  it("rests exactly on a chapter's pose in the middle of its slice", () => {
    CHAPTERS.forEach((chapter, i) => {
      const stage = stageAt(centre(i))
      stage.camera.forEach((v, i) => expect(v).toBeCloseTo(chapter.camera[i], 9))
      expect(stage.look).toEqual(chapter.look)
      expect(stage.explode).toBe(chapter.explode)
      expect(stage.node).toBe(chapter.node)
      expect(stage.link).toBe(chapter.link)
      expect(stage.rxAway).toBe(chapter.rxAway)
    })
  })

  it("stays still while you read: the middle of a slice does not move the camera", () => {
    for (let i = 0; i < CHAPTER_COUNT; i++) {
      const a = stageAt(centre(i) - 0.2 / CHAPTER_COUNT)
      const b = stageAt(centre(i) + 0.2 / CHAPTER_COUNT)
      a.camera.forEach((value, axis) => expect(value).toBeCloseTo(b.camera[axis], 9))
      expect(a.explode).toBeCloseTo(b.explode, 9)
    }
  })

  it("starts and ends on the first and last chapter", () => {
    stageAt(0).camera.forEach((v, i) => expect(v).toBeCloseTo(CHAPTERS[0].camera[i], 9))
    stageAt(1).camera.forEach((v, i) =>
      expect(v).toBeCloseTo(CHAPTERS[CHAPTER_COUNT - 1].camera[i], 9),
    )
  })

  it("moves between two chapters smoothly and without overshoot", () => {
    // from "shell" (explode 1) to "inside" (explode 2), around their boundary
    const from = CHAPTERS.findIndex((c) => c.id === "shell")
    const boundary = (from + 1) / CHAPTER_COUNT
    let last = -Infinity
    for (let k = -10; k <= 10; k++) {
      const { explode } = stageAt(boundary + (k / 10) * (0.25 / CHAPTER_COUNT))
      expect(explode).toBeGreaterThanOrEqual(last)
      expect(explode).toBeGreaterThanOrEqual(1)
      expect(explode).toBeLessThanOrEqual(2)
      last = explode
    }
  })

  it("brings the transmitter in before the radio link is drawn", () => {
    const node = CHAPTERS.findIndex((c) => c.id === "node")
    const system = CHAPTERS.findIndex((c) => c.id === "system")
    expect(node).toBeLessThan(system)
    expect(stageAt(centre(node)).node).toBe(1)
    expect(stageAt(centre(node)).link).toBe(0)
    expect(stageAt(centre(system)).link).toBe(1)
    expect(stageAt(centre(0)).node).toBe(0)
  })
})

describe("the lights", () => {
  it("cycle: green first, then red, and repeats", () => {
    expect(cycleState(0)).toBe("green")
    expect(cycleState(GREEN_SECONDS - 0.01)).toBe("green")
    expect(cycleState(GREEN_SECONDS + 0.01)).toBe("red")
    expect(cycleState(GREEN_SECONDS + RED_SECONDS + 0.01)).toBe("green")
    expect(cycleState(-0.5)).toBe("red") // never undefined before the clock starts
  })

  it("a fixed mode ignores the clock", () => {
    for (const t of [0, 1.7, 99]) {
      expect(lightState("green", t)).toBe("green")
      expect(lightState("red", t)).toBe("red")
      expect(lightState("off", t)).toBe("off")
    }
    expect(lightState("cycle", 0)).toBe("green")
  })
})

describe("taking the receiver apart", () => {
  it("names each part once, and no part is a loose screw or an inlay", () => {
    const names = RX_PARTS.map((p) => p.name)
    expect(new Set(names).size).toBe(names.length)
    expect(names).not.toContain("accent_inlay") // it stays in its groove in the front panel
  })

  it("first the optics, then the housing", () => {
    const optics = RX_PARTS.filter((p) => p.from === 0)
    const housing = RX_PARTS.filter((p) => p.from === 1)
    expect(optics.length).toBeGreaterThan(0)
    expect(housing.length).toBeGreaterThan(0)
    for (const p of optics) {
      expect(partProgress(p, 0)).toBe(0)
      expect(partProgress(p, 1)).toBe(1)
    }
    for (const p of housing) {
      expect(partProgress(p, 1)).toBe(0)
      expect(partProgress(p, 2)).toBe(1)
    }
  })

  it("eases in and out, never leaves 0..1", () => {
    for (const e of [-1, 0, 0.25, 0.5, 0.75, 1, 1.5, 2, 3]) {
      const v = partProgress({ from: 0 }, e)
      expect(v).toBeGreaterThanOrEqual(0)
      expect(v).toBeLessThanOrEqual(1)
    }
    expect(partProgress({ from: 0 }, 0.5)).toBeCloseTo(0.5)
  })

  it("the housing's screws stay while it is together, and go when it comes apart", () => {
    expect(screwScale(0)).toBe(1)
    expect(screwScale(1)).toBe(1) // only the optics are out: the housing and its screws are in place
    expect(screwScale(1.3)).toBe(0)
    expect(screwScale(2)).toBe(0)
    expect(screwScale(1.15)).toBeGreaterThan(0)
    expect(screwScale(1.15)).toBeLessThan(1)
  })

  it("the screws of the visors move with the visors", () => {
    const move = (name: string) => RX_PARTS.find((p) => p.name === name)?.move
    expect(move("light_red_screws")).toEqual(move("visor_red"))
    expect(move("light_green_screws")).toEqual(move("visor_green"))
  })
})

describe("the copy", () => {
  const parts = ["kicker", "title", "text", "metric", "metricNote", "chips"] as const

  it("every chapter has all its texts in both languages", () => {
    for (const chapter of CHAPTERS) {
      for (const part of parts) {
        const key = `story.${chapter.id}.${part}`
        // the opening chapter is a headline, it has no figure
        if (chapter.id === "intro" && (part === "metric" || part === "metricNote")) {
          expect(hasKey(key), key).toBe(false)
          continue
        }
        expect(hasKey(key), key).toBe(true)
        for (const lang of ["en", "uk"] as const) {
          expect(translate(lang, key as MessageKey).length, `${lang} ${key}`).toBeGreaterThan(0)
        }
      }
    }
  })

  it("every chapter points at a poster that exists and has a caption", () => {
    for (const chapter of CHAPTERS) {
      expect(POSTERS[chapter.poster]).toMatch(/\.webp$/)
      expect(hasKey(`story.poster.${chapter.poster}`)).toBe(true)
    }
  })

  it("never claims a figure the final design contradicts", () => {
    // The older parameter sheet said two cells and ~380 g; the final print guide has three 18650.
    for (const lang of ["en", "uk"] as const) {
      const text = [
        translate(lang, "story.inside.text"),
        translate(lang, "story.inside.metric"),
        translate(lang, "inside.spec.3.value"),
      ].join(" ")
      expect(text).toContain("3")
      expect(text).not.toMatch(/380/)
    }
  })
})

describe("when does the picture need frames at all", () => {
  it("a scene that has reached its pose is settled, one that is still moving is not", () => {
    for (let i = 0; i < CHAPTER_COUNT; i++) {
      const target = stageAt(centre(i))
      expect(stageSettled(target, target)).toBe(true)
    }
    const a = stageAt(centre(0))
    expect(stageSettled({ ...a, camera: [a.camera[0] + 0.01, a.camera[1], a.camera[2]] }, a)).toBe(
      false,
    )
    expect(stageSettled({ ...a, explode: a.explode + 0.05 }, a)).toBe(false)
    expect(stageSettled({ ...a, link: 0.5 }, a)).toBe(false)
    expect(stageSettled({ ...a, rxAway: 0.2 }, a)).toBe(false)
  })

  it("ignores differences nobody can see (the easing never lands exactly)", () => {
    const a = stageAt(centre(1))
    expect(
      stageSettled(
        { ...a, camera: [a.camera[0] + 1e-6, a.camera[1], a.camera[2]], explode: a.explode + 1e-5 },
        a,
      ),
    ).toBe(true)
  })

  it("lenses: only the lit one is a target", () => {
    expect(lensTargets("green")).toEqual({ red: 0, green: 1 })
    expect(lensTargets("red")).toEqual({ red: 1, green: 0 })
    expect(lensTargets("off")).toEqual({ red: 0, green: 0 })
  })
})
