import { describe, expect, it } from "vitest"
import { N_SUB } from "./constants"
import { makeStaticChannel } from "./channel"
import { ROOM, RX, STATIC_PATHS, SURFACES, TORSO_HEIGHT, TX, delayNs, personPath } from "./room"
import type { Vec3 } from "./room"

const dist = (a: Vec3, b: Vec3) => Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z)
const unit = (from: Vec3, to: Vec3): Vec3 => {
  const length = dist(from, to)
  return { x: (to.x - from.x) / length, y: (to.y - from.y) / length, z: (to.z - from.z) / length }
}

describe("room geometry", () => {
  it("has the direct path and one first-order reflection per surface", () => {
    expect(STATIC_PATHS.map((p) => p.id)).toEqual([
      "los",
      "wall-left",
      "wall-right",
      "wall-front",
      "wall-back",
      "floor",
      "ceiling",
    ])
  })

  it("keeps the router and the receiver inside the room", () => {
    for (const p of [TX, RX]) {
      expect(p.x).toBeGreaterThan(ROOM.xMin)
      expect(p.x).toBeLessThan(ROOM.xMax)
      expect(p.y).toBeGreaterThan(ROOM.yMin)
      expect(p.y).toBeLessThan(ROOM.yMax)
      expect(p.z).toBeGreaterThan(0)
      expect(p.z).toBeLessThan(ROOM.height)
    }
  })

  it("the direct path is the shortest and the strongest", () => {
    const [los, ...reflections] = STATIC_PATHS
    expect(los.amplitude).toBe(1)
    expect(los.length).toBeCloseTo(dist(TX, RX), 9)
    for (const path of reflections) {
      expect(path.length).toBeGreaterThan(los.length)
      expect(path.amplitude).toBeGreaterThan(0)
      expect(path.amplitude).toBeLessThan(los.amplitude)
    }
  })

  it.each(SURFACES.map((s) => [s.id, s] as const))(
    "%s: the reflection point is on the surface and the path obeys the law of reflection",
    (id, surface) => {
      const path = STATIC_PATHS.find((p) => p.id === id)!
      const [tx, point, rx] = path.points
      // the polyline length is the path length
      expect(dist(tx, point) + dist(point, rx)).toBeCloseTo(path.length, 9)
      // the point lies on the reflecting plane and inside the room
      expect(point[surface.axis]).toBeCloseTo(surface.value, 9)
      expect(point.x).toBeGreaterThanOrEqual(ROOM.xMin - 1e-9)
      expect(point.x).toBeLessThanOrEqual(ROOM.xMax + 1e-9)
      expect(point.y).toBeGreaterThanOrEqual(ROOM.yMin - 1e-9)
      expect(point.y).toBeLessThanOrEqual(ROOM.yMax + 1e-9)
      expect(point.z).toBeGreaterThanOrEqual(-1e-9)
      expect(point.z).toBeLessThanOrEqual(ROOM.height + 1e-9)
      // equal angles with the surface normal on both sides
      const incoming = unit(tx, point)
      const outgoing = unit(point, rx)
      expect(Math.abs(incoming[surface.axis])).toBeCloseTo(Math.abs(outgoing[surface.axis]), 9)
    },
  )

  it("a longer path with the same reflection loss is weaker (spreading)", () => {
    const wallLeft = STATIC_PATHS.find((p) => p.id === "wall-left")!
    const wallBack = STATIC_PATHS.find((p) => p.id === "wall-back")!
    // both are walls (same coefficient): the amplitude order follows the length order
    expect(wallLeft.length < wallBack.length).toBe(wallLeft.amplitude > wallBack.amplitude)
  })

  it("converts a path length to a propagation delay", () => {
    expect(delayNs(7.2)).toBeCloseTo(24.0, 1)
  })
})

describe("the person's reflection", () => {
  it("goes TX -> torso -> RX and changes length when the person walks", () => {
    const near = personPath({ x: 3, y: 1 }, 0.3)
    const far = personPath({ x: 3, y: 7 }, 0.3)
    expect(near.points[1]).toEqual({ x: 3, y: 1, z: TORSO_HEIGHT })
    expect(near.length).toBeCloseTo(dist(TX, near.points[1]) + dist(near.points[1], RX), 9)
    // walking toward the router/receiver end shortens the path: this is what the CSI sees
    expect(far.length).toBeLessThan(near.length)
  })
})

describe("the static channel", () => {
  it("is deterministic and frequency selective (multipath fading)", () => {
    const a = makeStaticChannel(7)
    const b = makeStaticChannel(7)
    expect(Array.from(a.re)).toEqual(Array.from(b.re))
    const amplitude = Array.from(a.re, (re, k) => Math.hypot(re, a.im[k]))
    expect(amplitude.every(Number.isFinite)).toBe(true)
    expect(amplitude).toHaveLength(N_SUB)
    expect(Math.max(...amplitude) / Math.min(...amplitude)).toBeGreaterThan(1.15)
  })

  it("differs a little between links but keeps the same structure", () => {
    const a = makeStaticChannel(7)
    const c = makeStaticChannel(7 + 7919)
    expect(Array.from(a.re)).not.toEqual(Array.from(c.re))
    const meanDiff =
      Array.from(a.re, (re, k) =>
        Math.abs(Math.hypot(re, a.im[k]) - Math.hypot(c.re[k], c.im[k])),
      ).reduce((sum, d) => sum + d, 0) / N_SUB
    expect(meanDiff).toBeLessThan(0.3)
  })
})
