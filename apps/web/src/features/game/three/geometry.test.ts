import { describe, expect, it } from "vitest"
import { RX, TX } from "@/csi/room"
import { pointAt, polylineLength, sceneOf, type V3 } from "./geometry"

const bent: V3[] = [
  [0, 0, 0],
  [3, 0, 0],
  [3, 4, 0],
]

describe("polyline helpers", () => {
  it("measures the length of a bent path", () => {
    expect(polylineLength(bent)).toBe(7)
    expect(polylineLength([[1, 1, 1]])).toBe(0)
  })

  it("walks along the path, around the corner, and clamps at both ends", () => {
    expect(pointAt(bent, 0)).toEqual([0, 0, 0])
    expect(pointAt(bent, 1.5)).toEqual([1.5, 0, 0])
    expect(pointAt(bent, 3)).toEqual([3, 0, 0])
    expect(pointAt(bent, 5)).toEqual([3, 2, 0])
    expect(pointAt(bent, 99)).toEqual([3, 4, 0])
    expect(pointAt(bent, -5)).toEqual([0, 0, 0])
  })

  it("survives a zero-length segment", () => {
    expect(
      pointAt(
        [
          [1, 1, 1],
          [1, 1, 1],
          [1, 3, 1],
        ],
        1,
      ),
    ).toEqual([1, 2, 1])
  })
})

describe("room to scene axes", () => {
  it("maps (x, y, z) to Three.js (x, z, -y)", () => {
    expect(sceneOf({ x: 2, y: 3, z: 1.5 })).toEqual([2, 1.5, -3])
    const [tx, ty, tz] = sceneOf(TX)
    expect([tx, ty, tz]).toEqual([TX.x, TX.z, -TX.y])
    expect(sceneOf(RX)[0]).toBeGreaterThan(sceneOf(TX)[0])
  })
})
