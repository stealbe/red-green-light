import { describe, expect, it } from "vitest"
import type { PlayerState } from "@/types/contracts"
import { SCENE, placePlayers, toScene } from "./scene"

function player(id: string, overrides: Partial<PlayerState> = {}): PlayerState {
  return {
    id,
    trackId: null,
    status: "active",
    motion: "unknown",
    quality: "unavailable",
    position: null,
    zoneId: null,
    ...overrides,
  }
}

describe("placePlayers", () => {
  it("lays players out in lanes at the start line when the source gives no positions", () => {
    const placed = placePlayers([player("1"), player("2")], "finish")
    expect(placed.map((p) => p.x)).toEqual([1.5, 4.5])
    expect(placed.every((p) => !p.measured && p.y < 1)).toBe(true)
  })

  it("shows a reported finish zone but still does not invent a position", () => {
    const [placed] = placePlayers([player("1", { zoneId: "finish" })], "finish")
    expect(placed.measured).toBe(false)
    expect(placed.y).toBeGreaterThan(SCENE.finishStartM)
  })

  it("uses measured positions and flags those outside the field (drawn clamped)", () => {
    const [inside, outside] = placePlayers(
      [player("1", { position: { x: 2, y: 3 } }), player("2", { position: { x: -1, y: 20 } })],
      "finish",
    )
    expect(inside).toMatchObject({ x: 2, y: 3, measured: true, outside: false })
    expect(outside).toMatchObject({ x: 0, y: SCENE.lengthM, measured: true, outside: true })
  })

  it("keeps status and motion for the renderer", () => {
    const [placed] = placePlayers([player("1", { status: "eliminated", motion: "move" })], "finish")
    expect(placed).toMatchObject({ status: "eliminated", motion: "move" })
  })

  it("handles an empty roster", () => {
    expect(placePlayers([], "finish")).toEqual([])
  })
})

describe("toScene", () => {
  it("maps (x, y, z) to Three.js axes as (x, z, -y)", () => {
    expect(toScene(2, 3)).toEqual([2, 0, -3])
    expect(toScene(2, 3, 1.5)).toEqual([2, 1.5, -3])
  })
})
