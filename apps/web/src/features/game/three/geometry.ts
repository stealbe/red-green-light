import type { Vec3 } from "@/csi/room"
import { toScene } from "../scene"

export type V3 = [number, number, number]

/** A room point (x across, y toward the finish, z up) in Three.js axes. */
export const sceneOf = (p: Vec3): V3 => toScene(p.x, p.y, p.z)

/** Total length of a polyline. */
export function polylineLength(points: readonly V3[]): number {
  let total = 0
  for (let i = 1; i < points.length; i++) {
    total += Math.hypot(
      points[i][0] - points[i - 1][0],
      points[i][1] - points[i - 1][1],
      points[i][2] - points[i - 1][2],
    )
  }
  return total
}

/** The point at `distance` along a polyline (clamped to its ends). */
export function pointAt(points: readonly V3[], distance: number): V3 {
  let remaining = Math.max(0, distance)
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1]
    const b = points[i]
    const length = Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2])
    if (remaining <= length || i === points.length - 1) {
      const t = length === 0 ? 0 : Math.min(remaining / length, 1)
      return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]
    }
    remaining -= length
  }
  return points[points.length - 1]
}
