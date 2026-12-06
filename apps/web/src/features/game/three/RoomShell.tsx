import { memo, useEffect, useMemo } from "react"
import { BoxGeometry, CanvasTexture, RepeatWrapping, SRGBColorSpace } from "three"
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
  // Keyed by the numbers, not by the array: a new literal on every render must not rebuild the
  // geometry (and its GPU buffers), and a replaced geometry is released.
  const [w, h, d] = size
  const geometry = useMemo(() => new BoxGeometry(w, h, d), [w, h, d])
  useEffect(() => () => geometry.dispose(), [geometry])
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
function Box({
  at,
  size,
  color,
  lift = 0,
}: {
  at: { x: number; y: number }
  size: V3
  color: string
  lift?: number
}) {
  const [x, , z] = toScene(at.x, at.y)
  return (
    <mesh geometry={UNIT_BOX} dispose={null} position={[x, lift + size[1] / 2, z]} scale={size}>
      <meshStandardMaterial color={color} />
    </mesh>
  )
}

/** One unit box shared by all the furniture: its size is a scale, so it is one GPU buffer. */
const UNIT_BOX = new BoxGeometry(1, 1, 1)

/** Wooden planks drawn once on a small canvas: a texture is far cheaper than hundreds of meshes. */
function useFloorTexture() {
  const texture = useMemo(() => {
    const size = 256
    const canvas = document.createElement("canvas")
    canvas.width = size
    canvas.height = size
    const ctx = canvas.getContext("2d")
    if (ctx) {
      const planks = 4
      const shades = ["#3b3340", "#352e3a", "#3f3744", "#38313d"]
      for (let i = 0; i < planks; i++) {
        ctx.fillStyle = shades[i % shades.length]
        ctx.fillRect(0, (i * size) / planks, size, size / planks)
        ctx.fillStyle = "rgba(0,0,0,0.35)"
        ctx.fillRect(0, (i * size) / planks, size, 2)
        // staggered butt joints
        ctx.fillRect(((i * 97) % size) + 8, (i * size) / planks, 2, size / planks)
      }
    }
    const texture = new CanvasTexture(canvas)
    texture.wrapS = texture.wrapT = RepeatWrapping
    texture.repeat.set(5, 6)
    texture.colorSpace = SRGBColorSpace
    texture.anisotropy = 2
    return texture
  }, [])
  useEffect(() => () => texture.dispose(), [texture])
  return texture
}

/** A pendant lamp over the middle of the room: the visible source of the warm light. */
function PendantLamp({ x, z, light }: { x: number; z: number; light: boolean }) {
  const top = ROOM.height
  return (
    <group position={[x, 0, z]}>
      <mesh position={[0, (top + 2.45) / 2, 0]}>
        <cylinderGeometry args={[0.012, 0.012, top - 2.45, 6]} />
        <meshStandardMaterial color="#18181b" />
      </mesh>
      <mesh position={[0, 2.38, 0]}>
        <coneGeometry args={[0.3, 0.2, 20, 1, true]} />
        <meshStandardMaterial color="#27272a" side={2} />
      </mesh>
      <mesh position={[0, 2.3, 0]}>
        <sphereGeometry args={[0.07, 12, 12]} />
        <meshBasicMaterial color="#ffe2b0" />
      </mesh>
      {/* one light, no shadows: it warms the floor and the furniture (full quality only) */}
      {light && (
        <pointLight
          position={[0, 2.25, 0]}
          color="#ffd9a0"
          intensity={26}
          distance={11}
          decay={1.6}
        />
      )}
    </group>
  )
}

/** A framed picture on a wall: a dark frame and a flat coloured "painting". */
function Picture({
  position,
  rotationY,
  size,
  color,
}: {
  position: V3
  rotationY: number
  size: [number, number]
  color: string
}) {
  return (
    <group position={position} rotation={[0, rotationY, 0]}>
      <mesh>
        <boxGeometry args={[size[0] + 0.08, size[1] + 0.08, 0.03]} />
        <meshStandardMaterial color="#1c1917" />
      </mesh>
      <mesh position={[0, 0, 0.02]}>
        <planeGeometry args={size} />
        <meshStandardMaterial color={color} emissive={color} emissiveIntensity={0.12} />
      </mesh>
    </group>
  )
}

/**
 * The room around the play field: a wooden floor, three walls (the front one is left out so that
 * the camera can look in), a window, a door, pictures, a pendant lamp and some furniture. The router
 * and the receiver stand on shelves. Everything is a handful of cheap meshes and one light.
 */
export const RoomShell = memo(function RoomShell({ lamp = true }: { lamp?: boolean }) {
  const width = ROOM.xMax - ROOM.xMin
  const length = ROOM.yMax - ROOM.yMin
  const { height } = ROOM
  const centreX = (ROOM.xMin + ROOM.xMax) / 2
  const centreY = (ROOM.yMin + ROOM.yMax) / 2
  const [, , centreZ] = toScene(centreX, centreY)
  const floor = useFloorTexture()
  const backZ = -ROOM.yMax
  const windowX = centreX + 1.4

  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[centreX, -0.004, centreZ]}>
        <planeGeometry args={[width, length]} />
        <meshStandardMaterial map={floor} roughness={0.85} />
      </mesh>

      {/* back wall (behind the finish), left wall, right wall */}
      <Panel position={[centreX, height / 2, backZ]} size={[width, height, 0.06]} />
      <Panel position={[ROOM.xMin, height / 2, centreZ]} size={[0.06, height, length]} />
      <Panel position={[ROOM.xMax, height / 2, centreZ]} size={[0.06, height, length]} />

      {/* baseboards */}
      <mesh position={[centreX, 0.06, backZ + 0.05]}>
        <boxGeometry args={[width, 0.12, 0.04]} />
        <meshStandardMaterial color="#d4d4d8" />
      </mesh>
      <mesh position={[ROOM.xMin + 0.05, 0.06, centreZ]}>
        <boxGeometry args={[0.04, 0.12, length]} />
        <meshStandardMaterial color="#d4d4d8" />
      </mesh>
      <mesh position={[ROOM.xMax - 0.05, 0.06, centreZ]}>
        <boxGeometry args={[0.04, 0.12, length]} />
        <meshStandardMaterial color="#d4d4d8" />
      </mesh>

      {/* window in the back wall: glass, frame, sill and a faint shaft of daylight */}
      <group position={[windowX, 1.7, backZ + 0.05]}>
        <mesh>
          <planeGeometry args={[2.2, 1.2]} />
          <meshBasicMaterial color="#7dd3fc" transparent opacity={0.3} />
        </mesh>
        {[
          [0, 0.62, 2.28, 0.05],
          [0, -0.62, 2.28, 0.05],
          [-1.12, 0, 0.05, 1.24],
          [1.12, 0, 0.05, 1.24],
          [0, 0, 0.04, 1.2],
        ].map(([px, py, w, h], i) => (
          <mesh key={i} position={[px, py, 0.01]}>
            <boxGeometry args={[w, h, 0.04]} />
            <meshStandardMaterial color="#e4e4e7" />
          </mesh>
        ))}
        <mesh position={[0, -0.68, 0.1]}>
          <boxGeometry args={[2.4, 0.04, 0.22]} />
          <meshStandardMaterial color="#e4e4e7" />
        </mesh>
        <mesh position={[0, -0.7, 1.2]} rotation={[-Math.PI / 2 + 0.05, 0, 0]}>
          <planeGeometry args={[2.0, 2.4]} />
          <meshBasicMaterial color="#bae6fd" transparent opacity={0.07} depthWrite={false} />
        </mesh>
      </group>

      {/* door in the left wall */}
      <group position={[ROOM.xMin + 0.05, 1.0, toScene(0, 1.8)[2]]} rotation={[0, Math.PI / 2, 0]}>
        <mesh position={[0, 0, -0.005]}>
          <boxGeometry args={[1.0, 2.0, 0.04]} />
          <meshStandardMaterial color="#e4e4e7" />
        </mesh>
        <mesh position={[0, 0, 0.02]}>
          <boxGeometry args={[0.86, 1.9, 0.03]} />
          <meshStandardMaterial color="#6b4f3a" />
        </mesh>
        <mesh position={[0.34, -0.05, 0.05]}>
          <sphereGeometry args={[0.035, 8, 8]} />
          <meshStandardMaterial color="#facc15" metalness={0.6} roughness={0.3} />
        </mesh>
      </group>

      {/* pictures */}
      <Picture
        position={[centreX - 1.6, 1.8, backZ + 0.06]}
        rotationY={0}
        size={[0.9, 0.6]}
        color="#b45309"
      />
      <Picture
        position={[ROOM.xMax - 0.06, 1.7, toScene(0, 5.6)[2]]}
        rotationY={-Math.PI / 2}
        size={[0.7, 0.9]}
        color="#0e7490"
      />

      <PendantLamp x={centreX} z={centreZ} light={lamp} />

      {/* shelves under the router (TX) and the receiver (RX) */}
      <Box at={TX} size={[0.55, TX.z - 0.15, 0.5]} color="#3b3b44" />
      <Box at={RX} size={[0.55, RX.z - 0.15, 0.5]} color="#3b3b44" />

      {/* sofa along the left wall: seat, back, two cushions */}
      <Box at={{ x: -0.5, y: 3.2 }} size={[0.9, 0.45, 2.0]} color="#3a3a52" />
      <Box at={{ x: -0.85, y: 3.2 }} size={[0.2, 0.9, 2.0]} color="#33334a" />
      <Box at={{ x: -0.5, y: 2.7 }} size={[0.5, 0.12, 0.7]} color="#6d28d9" lift={0.45} />
      <Box at={{ x: -0.5, y: 3.7 }} size={[0.5, 0.12, 0.7]} color="#0f766e" lift={0.45} />

      {/* bookcase on the right wall with a few books on its shelves */}
      <Box at={{ x: 6.75, y: 4.6 }} size={[0.35, 1.7, 1.5]} color="#3f3a34" />
      {[0.55, 1.05, 1.5].map((lift, i) => (
        <Box
          key={lift}
          at={{ x: 6.6, y: 4.6 + (i - 1) * 0.35 }}
          size={[0.2, 0.28, 0.55]}
          color={["#b91c1c", "#1d4ed8", "#a16207"][i]}
          lift={lift}
        />
      ))}

      {/* a little side table outside the play field */}
      <Box at={{ x: 6.6, y: 7.2 }} size={[0.45, 0.5, 0.45]} color="#44403c" />

      {/* plant in the front corner */}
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
})
