import { Plane, Vector3 } from "three"
import { ROOM } from "@/csi/room"

/**
 * Six planes that keep only what lies inside the room. The expanding radio waves use them as
 * `clippingPlanes`, so a wave stops at the walls, the floor and the ceiling instead of spreading
 * through them. A plane keeps the half-space where `normal . p + constant >= 0`.
 * Scene axes: x across the room, y up, z toward the viewer (z = -y of the room, see scene.ts).
 */
const INSET = 0.04

export const ROOM_CLIP_PLANES: Plane[] = [
  new Plane(new Vector3(1, 0, 0), -(ROOM.xMin + INSET)), // x >= xMin
  new Plane(new Vector3(-1, 0, 0), ROOM.xMax - INSET), // x <= xMax
  new Plane(new Vector3(0, 0, 1), ROOM.yMax - INSET), // z >= -yMax (the back wall)
  new Plane(new Vector3(0, 0, -1), -ROOM.yMin - INSET), // z <= -yMin (the open front)
  new Plane(new Vector3(0, -1, 0), ROOM.height - INSET), // y <= ceiling
]
