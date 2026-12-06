import { Vector3 } from "three"
import { describe, expect, it } from "vitest"
import { ROOM } from "@/csi/room"
import { ROOM_CLIP_PLANES } from "./clip"
import { sceneOf } from "./geometry"

const inside = (p: Vector3) => ROOM_CLIP_PLANES.every((plane) => plane.distanceToPoint(p) >= 0)

describe("room clipping planes", () => {
  it("keep the middle of the room and the router's corner", () => {
    expect(inside(new Vector3(...sceneOf({ x: 3, y: 4, z: 1 })))).toBe(true)
    expect(inside(new Vector3(...sceneOf({ x: -0.6, y: 8.6, z: 1.2 })))).toBe(true)
  })

  it("cut off everything beyond a wall, the ceiling or the open front", () => {
    const beyond: [number, number, number][] = [
      [ROOM.xMin - 0.5, 4, 1], // left wall
      [ROOM.xMax + 0.5, 4, 1], // right wall
      [3, ROOM.yMax + 0.5, 1], // back wall
      [3, ROOM.yMin - 0.5, 1], // in front of the open side
      [3, 4, ROOM.height + 0.5], // above the ceiling
    ]
    for (const [x, y, z] of beyond) {
      expect(inside(new Vector3(...sceneOf({ x, y, z }))), `${x},${y},${z}`).toBe(false)
    }
  })
})
