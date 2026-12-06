import { memo, useMemo, useRef } from "react"
import { useFrame } from "@react-three/fiber"
import { DoubleSide, SphereGeometry, type Mesh, type MeshBasicMaterial } from "three"
import { SCENE } from "@/features/game/scene"
import type { LabSummary, LinkSummary } from "@/csi/lab"
import { RX, STATIC_PATHS, TX, personPath, type RadioPath } from "@/csi/room"
import type { GameMode } from "@/types/contracts"
import { Beam } from "./Beam"
import { ROOM_CLIP_PLANES } from "./clip"
import { pointAt, polylineLength, sceneOf, type V3 } from "./geometry"

/**
 * Radio waves are drawn at a speed of 5 m/s instead of 3e8 m/s so that the eye can follow them
 * (the real crossing of this room takes ~25 ns). The distances are true, so a longer, reflected
 * path arrives visibly later than the direct one: that delay spread is what shapes the channel.
 */
const WAVE_SPEED = 5
const PERIOD_S = 1.6

/** Shared by every pulse and every shell: one buffer on the GPU instead of one per object. */
const PULSE_GEOMETRY = new SphereGeometry(1, 8, 8)
const SHELL_GEOMETRY = new SphereGeometry(1, 28, 14, 0, Math.PI * 2, 0, Math.PI / 2)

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
const PulseTrain = memo(function PulseTrain({
  points,
  color,
  size,
  count,
}: {
  points: V3[]
  color: string
  size: number
  count: number
}) {
  const meshes = useRef<(Mesh | null)[]>([])
  const total = useMemo(() => polylineLength(points), [points])

  useFrame((state) => {
    for (let i = 0; i < count; i++) {
      const mesh = meshes.current[i]
      if (!mesh) continue
      const phase = (state.clock.elapsedTime / PERIOD_S + i / count) % 1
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
      {Array.from({ length: count }, (_, i) => (
        <mesh
          key={i}
          geometry={PULSE_GEOMETRY}
          dispose={null}
          ref={(mesh) => {
            meshes.current[i] = mesh
          }}
        >
          <meshBasicMaterial color={color} transparent opacity={0.9} depthWrite={false} />
        </mesh>
      ))}
    </group>
  )
})

/** A faint disc on a wall, the floor or the ceiling where a reflection happens. */
const ReflectionSpot = memo(function ReflectionSpot({ path }: { path: RadioPath }) {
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
      <circleGeometry args={[0.22, 16]} />
      <meshBasicMaterial
        color="#38bdf8"
        transparent
        opacity={0.35}
        depthWrite={false}
        side={DoubleSide}
      />
    </mesh>
  )
})

const PREPARED_PATHS = STATIC_PATHS.map((path) => ({ path, points: path.points.map(sceneOf) }))

const StaticPaths = memo(function StaticPaths({ pulses }: { pulses: number }) {
  return (
    <group>
      {PREPARED_PATHS.map(({ path, points }) => (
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
          <PulseTrain
            points={points}
            color="#7dd3fc"
            size={0.06 + 0.07 * path.amplitude}
            count={pulses}
          />
          {path.kind !== "los" && <ReflectionSpot path={path} />}
        </group>
      ))}
    </group>
  )
})

const WAVE_RINGS = 3
const MAX_RADIUS = 11

/**
 * The router's waves spreading through the room. Everything they are drawn with is clipped by the
 * room's walls, floor and ceiling, so a wave stops where the room ends instead of passing through
 * the walls, and solid furniture hides the part of the wave behind it (the depth test). In the full
 * quality the waves are also a thin hemispherical shell, in the economy mode only rings on the floor.
 */
const EmissionWaves = memo(function EmissionWaves({ shell }: { shell: boolean }) {
  const rings = useRef<(Mesh | null)[]>([])
  const shells = useRef<(Mesh | null)[]>([])
  const [x, , z] = sceneOf(TX)

  useFrame((state) => {
    for (let i = 0; i < WAVE_RINGS; i++) {
      const u = (state.clock.elapsedTime / (PERIOD_S * 2.4) + i / WAVE_RINGS) % 1
      const fade = (1 - u) * (1 - u)
      const ring = rings.current[i]
      if (ring) {
        ring.scale.setScalar(0.25 + u * MAX_RADIUS)
        ;(ring.material as MeshBasicMaterial).opacity = 0.6 * fade
      }
      const dome = shells.current[i]
      if (dome) {
        dome.scale.setScalar(0.25 + u * MAX_RADIUS)
        ;(dome.material as MeshBasicMaterial).opacity = 0.09 * fade
      }
    }
  })

  return (
    <group>
      {Array.from({ length: WAVE_RINGS }, (_, i) => (
        <mesh
          key={`ring-${i}`}
          ref={(mesh) => {
            rings.current[i] = mesh
          }}
          rotation={[-Math.PI / 2, 0, 0]}
          position={[x, 0.03, z]}
        >
          <ringGeometry args={[0.97, 1, 48]} />
          <meshBasicMaterial
            color="#38bdf8"
            transparent
            opacity={0.2}
            depthWrite={false}
            side={DoubleSide}
            clippingPlanes={ROOM_CLIP_PLANES}
          />
        </mesh>
      ))}
      {shell &&
        Array.from({ length: WAVE_RINGS }, (_, i) => (
          <mesh
            key={`shell-${i}`}
            ref={(mesh) => {
              shells.current[i] = mesh
            }}
            geometry={SHELL_GEOMETRY}
            dispose={null}
            position={[x, 0, z]}
          >
            <meshBasicMaterial
              color="#7dd3fc"
              transparent
              opacity={0.06}
              depthWrite={false}
              side={DoubleSide}
              clippingPlanes={ROOM_CLIP_PLANES}
            />
          </mesh>
        ))}
    </group>
  )
})

interface PersonPathProps {
  link: LinkSummary
  mode: GameMode
  pulses: number
}

/** The summary is a fresh object ten times a second; only a change that is visible re-renders. */
function samePersonPath(a: PersonPathProps, b: PersonPathProps): boolean {
  return (
    a.mode === b.mode &&
    a.pulses === b.pulses &&
    a.link.id === b.link.id &&
    a.link.state === b.link.state &&
    a.link.x === b.link.x &&
    a.link.y === b.link.y
  )
}

/** TX -> person -> RX for one simulated person: this is the path that changes when they move. */
const PersonPath = memo(function PersonPath({ link, mode, pulses }: PersonPathProps) {
  // Build B has no spatial view: its reflection is drawn at the middle of the play zone.
  const x = mode === "A" ? link.x : SCENE.widthM / 2
  const y = mode === "A" ? link.y : SCENE.lengthM / 2
  const points = useMemo(() => personPath({ x, y }, 0.3).points.map(sceneOf), [x, y])
  const look = personLook(link.state)
  return (
    <group>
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
      {look.opacity > 0 && (
        <PulseTrain points={points} color={look.color} size={look.size} count={pulses} />
      )}
    </group>
  )
}, samePersonPath)

const RadioNode = memo(function RadioNode({ at, color }: { at: V3; color: string }) {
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
        <sphereGeometry args={[0.05, 10, 10]} />
        <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.6} />
      </mesh>
    </group>
  )
})

const TX_AT = sceneOf(TX)
const RX_AT = sceneOf(RX)

/** Everything that makes the radio channel visible in the room. */
export function RadioWaves({
  radio,
  mode,
  pulses,
  shell,
}: {
  radio: LabSummary
  mode: GameMode
  /** Pulses per path (fewer in the economy mode). */
  pulses: number
  /** The 3D wave shell (full quality only). */
  shell: boolean
}) {
  return (
    <group>
      <RadioNode at={TX_AT} color="#38bdf8" />
      <RadioNode at={RX_AT} color="#c084fc" />
      <EmissionWaves shell={shell} />
      <StaticPaths pulses={pulses} />
      {radio.links.map((link) => (
        <PersonPath key={link.id} link={link} mode={mode} pulses={pulses} />
      ))}
    </group>
  )
}
