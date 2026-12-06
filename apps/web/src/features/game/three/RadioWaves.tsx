import { useMemo, useRef } from "react"
import { useFrame } from "@react-three/fiber"
import { DoubleSide, type Mesh, type MeshBasicMaterial } from "three"
import { SCENE } from "@/features/game/scene"
import type { LabSummary, LinkSummary } from "@/csi/lab"
import { RX, STATIC_PATHS, TX, personPath, type RadioPath } from "@/csi/room"
import type { GameMode } from "@/types/contracts"
import { Beam } from "./Beam"
import { pointAt, polylineLength, sceneOf, type V3 } from "./geometry"

/**
 * Radio waves are drawn at a speed of 5 m/s instead of 3e8 m/s so that the eye can follow them
 * (the real crossing of this room takes ~25 ns). The distances are true, so a longer, reflected
 * path arrives visibly later than the direct one: that delay spread is what shapes the channel.
 */
const WAVE_SPEED = 5
const PERIOD_S = 1.6
const PULSES_PER_PATH = 2

/** Pulse colour for a person's reflection by what the detector says about it. */
function personLook(state: LinkSummary["state"]) {
  switch (state) {
    case "move":
      return { color: "#fb923c", opacity: 0.6, size: 0.2, pulse: 0.3 }
    case "unknown":
      return { color: "#facc15", opacity: 0.45, size: 0.15, pulse: 0 }
    case "calibrating":
      return { color: "#71717a", opacity: 0.0, size: 0.1, pulse: 0 }
    default:
      return { color: "#2dd4bf", opacity: 0.35, size: 0.12, pulse: 0 }
  }
}

/** Small glowing spheres that leave the router together and run along a path. */
function PulseTrain({ points, color, size }: { points: V3[]; color: string; size: number }) {
  const meshes = useRef<(Mesh | null)[]>([])
  const total = useMemo(() => polylineLength(points), [points])

  useFrame((state) => {
    for (let i = 0; i < PULSES_PER_PATH; i++) {
      const mesh = meshes.current[i]
      if (!mesh) continue
      const phase = (state.clock.elapsedTime / PERIOD_S + i / PULSES_PER_PATH) % 1
      const travelled = phase * PERIOD_S * WAVE_SPEED
      mesh.visible = travelled <= total
      if (!mesh.visible) continue
      const [x, y, z] = pointAt(points, travelled)
      mesh.position.set(x, y, z)
      // fade a little with distance: spreading loss
      mesh.scale.setScalar(size * (1 - 0.45 * (travelled / total)))
    }
  })

  return (
    <group>
      {Array.from({ length: PULSES_PER_PATH }, (_, i) => (
        <mesh
          key={i}
          ref={(mesh) => {
            meshes.current[i] = mesh
          }}
        >
          <sphereGeometry args={[1, 10, 10]} />
          <meshBasicMaterial color={color} transparent opacity={0.9} depthWrite={false} />
        </mesh>
      ))}
    </group>
  )
}

/** A faint disc on a wall, the floor or the ceiling where a reflection happens. */
function ReflectionSpot({ path }: { path: RadioPath }) {
  const point = path.points[1]
  if (!point) return null
  const rotation: V3 =
    path.id.includes("left") || path.id.includes("right")
      ? [0, Math.PI / 2, 0]
      : path.id.includes("floor") || path.id.includes("ceiling")
        ? [-Math.PI / 2, 0, 0]
        : [0, 0, 0]
  const at = sceneOf(point)
  // nudge the disc off the surface so it does not z-fight with it
  const nudge: V3 = [
    path.id === "wall-left" ? 0.04 : path.id === "wall-right" ? -0.04 : 0,
    path.id === "floor" ? 0.02 : path.id === "ceiling" ? -0.04 : 0,
    path.id === "wall-back" ? 0.04 : path.id === "wall-front" ? -0.04 : 0,
  ]
  return (
    <mesh position={[at[0] + nudge[0], at[1] + nudge[1], at[2] + nudge[2]]} rotation={rotation}>
      <circleGeometry args={[0.22, 24]} />
      <meshBasicMaterial
        color="#38bdf8"
        transparent
        opacity={0.35}
        depthWrite={false}
        side={DoubleSide}
      />
    </mesh>
  )
}

function StaticPaths() {
  const prepared = useMemo(
    () => STATIC_PATHS.map((path) => ({ path, points: path.points.map(sceneOf) })),
    [],
  )
  return (
    <group>
      {prepared.map(({ path, points }) => (
        <group key={path.id}>
          {points.slice(1).map((to, i) => (
            <Beam
              key={i}
              from={points[i]}
              to={to}
              color="#38bdf8"
              opacity={0.2 + 0.35 * path.amplitude}
              radius={0.012}
            />
          ))}
          <PulseTrain points={points} color="#7dd3fc" size={0.06 + 0.07 * path.amplitude} />
          {path.kind !== "los" && <ReflectionSpot path={path} />}
        </group>
      ))}
    </group>
  )
}

/** The router's waves spreading over the floor. */
function EmissionRings() {
  const rings = useRef<(Mesh | null)[]>([])
  const [x, , z] = sceneOf(TX)
  useFrame((state) => {
    rings.current.forEach((ring, i) => {
      if (!ring) return
      const u = (state.clock.elapsedTime / (PERIOD_S * 2) + i / 3) % 1
      ring.scale.setScalar(0.25 + u * 9)
      ;(ring.material as MeshBasicMaterial).opacity = 0.55 * (1 - u) * (1 - u)
    })
  })
  return (
    <group>
      {[0, 1, 2].map((i) => (
        <mesh
          key={i}
          ref={(mesh) => {
            rings.current[i] = mesh
          }}
          rotation={[-Math.PI / 2, 0, 0]}
          position={[x, 0.03, z]}
        >
          <ringGeometry args={[0.96, 1, 72]} />
          <meshBasicMaterial
            color="#38bdf8"
            transparent
            opacity={0.2}
            depthWrite={false}
            side={DoubleSide}
          />
        </mesh>
      ))}
    </group>
  )
}

/** TX -> person -> RX for every simulated person: this is the path that changes when they move. */
function PersonPaths({ radio, mode }: { radio: LabSummary; mode: GameMode }) {
  return (
    <group>
      {radio.links.map((link) => {
        // Build B has no spatial view: its reflection is drawn at the middle of the play zone.
        const where =
          mode === "A" ? { x: link.x, y: link.y } : { x: SCENE.widthM / 2, y: SCENE.lengthM / 2 }
        const path = personPath(where, 0.3)
        const points = path.points.map(sceneOf)
        const look = personLook(link.state)
        return (
          <group key={link.id}>
            {points.slice(1).map((to, i) => (
              <Beam
                key={i}
                from={points[i]}
                to={to}
                color={look.color}
                opacity={look.opacity * 0.6}
                pulse={look.pulse}
                radius={0.025}
              />
            ))}
            {look.opacity > 0 && <PulseTrain points={points} color={look.color} size={look.size} />}
          </group>
        )
      })}
    </group>
  )
}

function RadioNode({ at, color }: { at: V3; color: string }) {
  return (
    <group position={at}>
      <mesh>
        <boxGeometry args={[0.55, 0.3, 0.3]} />
        <meshStandardMaterial color="#27272a" />
      </mesh>
      <mesh position={[-0.15, 0.3, 0]}>
        <cylinderGeometry args={[0.015, 0.015, 0.4, 6]} />
        <meshStandardMaterial color="#a1a1aa" />
      </mesh>
      <mesh position={[0.15, 0.3, 0]}>
        <cylinderGeometry args={[0.015, 0.015, 0.4, 6]} />
        <meshStandardMaterial color="#a1a1aa" />
      </mesh>
      <mesh position={[0, 0, 0.16]}>
        <sphereGeometry args={[0.05, 12, 12]} />
        <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.6} />
      </mesh>
    </group>
  )
}

/** Everything that makes the radio channel visible in the room. */
export function RadioWaves({ radio, mode }: { radio: LabSummary; mode: GameMode }) {
  return (
    <group>
      <RadioNode at={sceneOf(TX)} color="#38bdf8" />
      <RadioNode at={sceneOf(RX)} color="#c084fc" />
      <EmissionRings />
      <StaticPaths />
      <PersonPaths radio={radio} mode={mode} />
    </group>
  )
}
