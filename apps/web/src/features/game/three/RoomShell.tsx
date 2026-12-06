import { useMemo } from "react"
import { BoxGeometry } from "three"
import { ROOM, RX, TX } from "@/csi/room"
import { toScene } from "../scene"
import type { V3 } from "./geometry"

/** A translucent slab with a visible edge frame, so the room reads as a space, not a plane. */
function Panel({
  position,
  size,
  color = "#3a3a46",
  opacity = 0.5,
}: {
  position: V3
  size: V3
  color?: string
  opacity?: number
}) {
  const geometry = useMemo(() => new BoxGeometry(...size), [size])
  return (
    <group position={position}>
      <mesh geometry={geometry}>
        <meshStandardMaterial color={color} transparent opacity={opacity} depthWrite={false} />
      </mesh>
      <lineSegments>
        <edgesGeometry args={[geometry]} />
        <lineBasicMaterial color="#8b8b97" transparent opacity={0.85} />
      </lineSegments>
    </group>
  )
}

/** Solid furniture box standing on the floor (base at z = 0). */
function Box({ at, size, color }: { at: { x: number; y: number }; size: V3; color: string }) {
  const [x, , z] = toScene(at.x, at.y)
  return (
    <mesh position={[x, size[1] / 2, z]}>
      <boxGeometry args={size} />
      <meshStandardMaterial color={color} />
    </mesh>
  )
}

/**
 * The room around the play field: floor, three walls (the front one is left out so that the camera
 * can look in), a window and a little furniture. The router and the receiver stand on shelves.
 */
export function RoomShell() {
  const width = ROOM.xMax - ROOM.xMin
  const length = ROOM.yMax - ROOM.yMin
  const { height } = ROOM
  const centreX = (ROOM.xMin + ROOM.xMax) / 2
  const centreY = (ROOM.yMin + ROOM.yMax) / 2
  const [, , centreZ] = toScene(centreX, centreY)

  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[centreX, -0.004, centreZ]}>
        <planeGeometry args={[width, length]} />
        <meshStandardMaterial color="#26262e" />
      </mesh>

      {/* back wall (behind the finish), left wall, right wall */}
      <Panel position={[centreX, height / 2, -ROOM.yMax]} size={[width, height, 0.06]} />
      <Panel position={[ROOM.xMin, height / 2, centreZ]} size={[0.06, height, length]} />
      <Panel position={[ROOM.xMax, height / 2, centreZ]} size={[0.06, height, length]} />

      {/* window in the back wall */}
      <mesh position={[centreX + 1.4, 1.7, -ROOM.yMax + 0.05]}>
        <planeGeometry args={[2.2, 1.2]} />
        <meshBasicMaterial color="#7dd3fc" transparent opacity={0.22} />
      </mesh>

      {/* shelves under the router (TX) and the receiver (RX) */}
      <Box at={TX} size={[0.55, TX.z - 0.15, 0.5]} color="#3b3b44" />
      <Box at={RX} size={[0.55, RX.z - 0.15, 0.5]} color="#3b3b44" />
      {/* sofa along the left wall, a bookcase on the right, a plant in the front corner */}
      <Box at={{ x: -0.5, y: 3.2 }} size={[0.9, 0.45, 2.0]} color="#3a3a52" />
      <Box at={{ x: -0.85, y: 3.2 }} size={[0.2, 0.9, 2.0]} color="#33334a" />
      <Box at={{ x: 6.75, y: 4.6 }} size={[0.35, 1.7, 1.5]} color="#3f3a34" />
      <group position={toScene(6.4, 0.2)}>
        <mesh position={[0, 0.18, 0]}>
          <cylinderGeometry args={[0.18, 0.14, 0.36, 12]} />
          <meshStandardMaterial color="#44403c" />
        </mesh>
        <mesh position={[0, 0.65, 0]}>
          <sphereGeometry args={[0.36, 14, 14]} />
          <meshStandardMaterial color="#166534" />
        </mesh>
      </group>
    </group>
  )
}
