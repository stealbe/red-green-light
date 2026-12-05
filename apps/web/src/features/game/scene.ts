import type { MotionState, PlayerState, PlayerStatus } from "@/types/contracts"

/**
 * PROVISIONAL scene manifest. Field size and zones must be agreed with the RF and 3D owners (D07)
 * and then come from a versioned manifest; these numbers are placeholders, not measurements.
 * Convention (data-contracts.md): origin at the left end of the starting line, +x across the field,
 * +y toward the finish, meters. Three.js maps (x, y, z) -> (x, z, -y).
 */
export const SCENE = {
  id: "provisional-v0",
  widthM: 6,
  lengthM: 8,
  finishStartM: 7,
} as const

export interface Placement {
  id: string
  x: number
  y: number
  status: PlayerStatus
  motion: MotionState
  /** True when the position comes from the source; false when it is a lane/zone layout. */
  measured: boolean
  /** A reported position outside the field is diagnostic only; it is drawn clamped. */
  outside: boolean
}

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value))

/** Map the game's players onto the field without inventing positions the source did not give. */
export function placePlayers(
  players: PlayerState[],
  finishZoneId: string,
  scene: typeof SCENE = SCENE,
): Placement[] {
  return players.map((player, index) => {
    const laneX = ((index + 0.5) * scene.widthM) / Math.max(players.length, 1)
    const common = { id: player.id, status: player.status, motion: player.motion }
    if (player.position) {
      const { x, y } = player.position
      return {
        ...common,
        x: clamp(x, 0, scene.widthM),
        y: clamp(y, 0, scene.lengthM),
        measured: true,
        outside: x < 0 || x > scene.widthM || y < 0 || y > scene.lengthM,
      }
    }
    // No position: a reported zone is real data; anything else stays on the start line.
    const atFinish = player.zoneId === finishZoneId
    return {
      ...common,
      x: laneX,
      y: atFinish ? scene.lengthM - 0.5 : 0.3,
      measured: false,
      outside: false,
    }
  })
}

/** The documented mapping to Three.js axes: (x, y, z) -> (x, z, -y); ground plane has z = 0. */
export function toScene(x: number, y: number, height = 0): [number, number, number] {
  return [x, height, -y]
}
