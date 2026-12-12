import { describe, expect, it } from "vitest"
import { hasKey, translate, type MessageKey } from "@/i18n"
import cameraFile from "./cameras.json"
import {
  CHAPTERS,
  CHAPTER_COUNT,
  GREEN_SECONDS,
  NODE_AWAY_X,
  NODE_X,
  RED_SECONDS,
  RX_AWAY_X,
  chapterAt,
  cycleState,
  lensTargets,
  lightState,
  stageAt,
  stageSettled,
  type Vec3,
} from "./chapters"
import { POSTERS } from "./models"

const centre = (index: number) => (index + 0.5) / CHAPTER_COUNT
/** Where the reading part of chapter i starts (s = 0) and ends (s = 1). */
const reading = (index: number, s: number) => (index + 0.25 + 0.5 * s) / CHAPTER_COUNT
const near = (a: Vec3, b: Vec3, digits = 9) =>
  a.forEach((value, axis) => expect(value).toBeCloseTo(b[axis], digits))
const dist = (a: Vec3, b: Vec3) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2])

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
  it("holds a chapter's state while you read it; the camera starts on the chapter's pose", () => {
    CHAPTERS.forEach((chapter, i) => {
      const start = stageAt(reading(i, 0))
      near(start.camera, chapter.camera)
      near(start.look, chapter.look)
      // a chapter that takes the transmitter apart as you read starts it assembled
      expect(stageAt(reading(i, 0)).txExplode).toBeCloseTo(
        chapter.txExplodeFrom ?? chapter.txExplode,
        9,
      )
      for (const s of [0.6, 0.8, 1]) {
        expect(stageAt(reading(i, s)).txExplode).toBeCloseTo(chapter.txExplode, 9)
      }
      for (const s of [0, 0.5, 1]) {
        const stage = stageAt(reading(i, s))
        expect(stage.explode).toBeCloseTo(chapter.explode, 9)
        expect(stage.node).toBeCloseTo(chapter.node, 9)
        expect(stage.link).toBeCloseTo(chapter.link, 9)
        expect(stage.rxAway).toBeCloseTo(chapter.rxAway, 9)
      }
    })
  })

  it("a chapter without a sweep keeps the camera still while you read", () => {
    CHAPTERS.forEach((chapter, i) => {
      if (chapter.sweep) return
      near(stageAt(reading(i, 0)).camera, stageAt(reading(i, 1)).camera)
    })
  })

  it("in the chapters about the inside the camera goes round the subject while you read", () => {
    for (const id of ["shell", "inside", "node"] as const) {
      const i = CHAPTERS.findIndex((c) => c.id === id)
      const chapter = CHAPTERS[i]
      expect(chapter.sweep, id).toBeDefined()
      const end = stageAt(reading(i, 1))
      near(end.camera, chapter.sweep!.camera)
      // an arc around the point of interest: the distance stays (nearly) the same on the way
      const r0 = dist(chapter.camera, chapter.look)
      const r1 = dist(chapter.sweep!.camera, chapter.sweep!.look)
      for (let k = 0; k <= 10; k++) {
        const s = stageAt(reading(i, k / 10))
        const r = dist(s.camera, s.look)
        expect(r).toBeGreaterThanOrEqual(Math.min(r0, r1) - 1e-9)
        expect(r).toBeLessThanOrEqual(Math.max(r0, r1) + 1e-9)
      }
      // and it does turn: at least 20 degrees around
      const a0 = Math.atan2(
        chapter.camera[0] - chapter.look[0],
        chapter.camera[2] - chapter.look[2],
      )
      const sw = chapter.sweep!
      const a1 = Math.atan2(sw.camera[0] - sw.look[0], sw.camera[2] - sw.look[2])
      let turn = Math.abs(a1 - a0)
      if (turn > Math.PI) turn = 2 * Math.PI - turn
      expect(turn * (180 / Math.PI), id).toBeGreaterThan(20)
    }
  })

  it("starts and ends on the first and last chapter", () => {
    near(stageAt(0).camera, CHAPTERS[0].camera)
    near(
      stageAt(1).camera,
      CHAPTERS[CHAPTER_COUNT - 1].sweep?.camera ?? CHAPTERS[CHAPTER_COUNT - 1].camera,
    )
  })

  it("moves continuously: no jump anywhere along the scroll", () => {
    let prev = stageAt(0)
    for (let k = 1; k <= 3000; k++) {
      const next = stageAt(k / 3000)
      // the longest move (back of the receiver -> the transmitter) is ~1 cm per step; a jump is metres
      expect(dist(prev.camera, next.camera)).toBeLessThan(0.02)
      // the receiver may be put together quickly where it cannot be seen (far out to the left)
      if (next.rxAway < 0.85) expect(Math.abs(prev.explode - next.explode)).toBeLessThan(0.05)
      expect(Math.abs(prev.txExplode - next.txExplode)).toBeLessThan(0.05)
      prev = next
    }
  })

  it("never flies the camera through a device", () => {
    // distance from the camera to the vertical axis of a device standing at (x, 0, 0)
    const toAxis = (c: Vec3, x: number, top: number) => {
      const dy = c[1] < 0 ? -c[1] : c[1] > top ? c[1] - top : 0
      return Math.hypot(Math.hypot(c[0] - x, c[2]), dy)
    }
    for (let k = 0; k <= 2000; k++) {
      const s = stageAt(k / 2000)
      expect(toAxis(s.camera, -RX_AWAY_X * s.rxAway, 0.31)).toBeGreaterThan(0.2)
      const txX = NODE_AWAY_X + (NODE_X - NODE_AWAY_X) * s.node
      expect(toAxis(s.camera, txX, 0.25)).toBeGreaterThan(0.2)
    }
  })

  it("takes the receiver apart or puts it together only while it is out of the picture", () => {
    // going through the animation backwards (2 -> 0) passes the optics-out state at 1: it must not
    // happen where it can be seen
    for (let k = 0; k <= 4000; k++) {
      const s = stageAt(k / 4000)
      if (s.rxAway > 0.02 && s.rxAway < 0.98) {
        const settled = Math.abs(s.explode - 2) < 1e-6 || Math.abs(s.explode) < 1e-6
        if (!settled) expect(s.rxAway, `explode ${s.explode}`).toBeGreaterThan(0.85)
      }
    }
  })

  it("brings the transmitter on stage first, then takes it apart; puts it together for the link", () => {
    const node = CHAPTERS.findIndex((c) => c.id === "node")
    const system = CHAPTERS.findIndex((c) => c.id === "system")
    expect(stageAt(reading(node, 0)).txExplode).toBe(0) // it arrives assembled...
    expect(stageAt(reading(node, 1)).txExplode).toBe(1) // ...and is taken apart as you read
    expect(stageAt(centre(system)).txExplode).toBe(0)
    for (let k = 0; k <= 2000; k++) {
      const s = stageAt(k / 2000)
      if (s.txExplode > 1e-6) expect(s.node).toBeGreaterThan(0.45)
    }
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

describe("cameras.json (written by design/blender/explode)", () => {
  it("has a camera for every chapter and nothing else", () => {
    expect(Object.keys(cameraFile).sort()).toEqual(CHAPTERS.map((c) => c.id).sort())
  })

  it("only the chapters about the parts have a sweep", () => {
    expect(CHAPTERS.filter((c) => c.sweep).map((c) => c.id)).toEqual(["shell", "inside", "node"])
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
    expect(stageSettled({ ...a, txExplode: a.txExplode + 0.05 }, a)).toBe(false)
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
