import { Canvas, useFrame, useThree } from "@react-three/fiber"
import { useEffect, useMemo, useRef } from "react"
import { Quaternion, Vector3, type Group, type MeshBasicMaterial } from "three"
import { RADIO } from "@/csi/constants"
import type { LabSummary, LinkSummary } from "@/csi/lab"
import type { GameMode, GamePhase, MotionState, PlayerStatus } from "@/types/contracts"
import { SCENE, toScene, type Placement } from "./scene"

const STATUS_COLOR: Record<PlayerStatus, string> = {
  active: "#60a5fa",
  eliminated: "#71717a",
  finished: "#22c55e",
}

function lampColor(phase: GamePhase): string {
  if (phase === "green") return "#22c55e"
  if (phase === "red" || phase === "red_grace") return "#ef4444"
  return "#27272a"
}

/** Radio beam colour by detector state: the channel "lights up" when it sees motion. */
function beamLook(state: LinkSummary["state"]): { color: string; opacity: number; pulse: number } {
  switch (state) {
    case "move":
      return { color: "#fb923c", opacity: 0.55, pulse: 0.35 }
    case "unknown":
      return { color: "#facc15", opacity: 0.4, pulse: 0 }
    case "calibrating":
      return { color: "#71717a", opacity: 0.18, pulse: 0 }
    default:
      return { color: "#2dd4bf", opacity: 0.2, pulse: 0 }
  }
}

function Camera() {
  const camera = useThree((s) => s.camera)
  useEffect(() => {
    camera.position.set(SCENE.widthM / 2, 6.2, 5.6)
    camera.lookAt(SCENE.widthM / 2, 0, -SCENE.lengthM / 2 - 0.3)
  }, [camera])
  return null
}

type Vec3 = [number, number, number]

/** A thin cylinder between two points, optionally pulsing (a radio path). */
function Beam({
  from,
  to,
  color,
  opacity,
  pulse = 0,
  radius = 0.025,
}: {
  from: Vec3
  to: Vec3
  color: string
  opacity: number
  pulse?: number
  radius?: number
}) {
  const material = useRef<MeshBasicMaterial>(null)
  const { position, quaternion, length } = useMemo(() => {
    const a = new Vector3(...from)
    const b = new Vector3(...to)
    const direction = b.clone().sub(a)
    const len = direction.length()
    return {
      position: a.clone().add(b).multiplyScalar(0.5).toArray() as Vec3,
      quaternion: new Quaternion().setFromUnitVectors(new Vector3(0, 1, 0), direction.normalize()),
      length: len,
    }
  }, [from, to])

  useFrame((state) => {
    if (material.current && pulse > 0) {
      material.current.opacity =
        opacity + pulse * 0.5 * (1 + Math.sin(state.clock.elapsedTime * 14))
    }
  })

  return (
    <mesh position={position} quaternion={quaternion}>
      <cylinderGeometry args={[radius, radius, length, 6]} />
      <meshBasicMaterial ref={material} color={color} transparent opacity={opacity} />
    </mesh>
  )
}

function RadioNode({ at, label, color }: { at: Vec3; label: string; color: string }) {
  return (
    <group position={at} name={label}>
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
function RadioLayer({ radio, mode }: { radio: LabSummary; mode: GameMode }) {
  const tx = toScene(RADIO.tx.x, RADIO.tx.y, 0.9)
  const rx = toScene(RADIO.rx.x, RADIO.rx.y, 0.9)
  const centre: Vec3 = toScene(SCENE.widthM / 2, SCENE.lengthM / 2, 0.9)

  return (
    <group>
      <RadioNode at={tx} label="tx" color="#38bdf8" />
      <RadioNode at={rx} label="rx" color="#c084fc" />
      <Beam from={tx} to={rx} color="#38bdf8" opacity={0.2} />
      {radio.links.map((link) => {
        const look = beamLook(link.state)
        // Build B has no spatial view: its reflection is drawn at the middle of the zone.
        const person: Vec3 = mode === "A" ? toScene(link.x, link.y, 0.9) : centre
        return (
          <group key={link.id}>
            <Beam from={tx} to={person} {...look} />
            <Beam from={person} to={rx} {...look} />
          </group>
        )
      })}
    </group>
  )
}

/** Build B: the whole play area as one "zone" that glows while it senses motion. */
function ZoneGlow({ state }: { state: MotionState | LinkSummary["state"] }) {
  const material = useRef<MeshBasicMaterial>(null)
  const { widthM: w, lengthM: l } = SCENE
  const [cx, , cz] = toScene(w / 2, l / 2)
  const look = beamLook(state as LinkSummary["state"])
  const base = state === "move" ? 0.22 : state === "unknown" ? 0.12 : 0.04

  useFrame((s) => {
    if (material.current) {
      material.current.opacity =
        state === "move" ? base + 0.1 * (1 + Math.sin(s.clock.elapsedTime * 12)) : base
    }
  })

  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[cx, 0.012, cz]}>
      <planeGeometry args={[w, l]} />
      <meshBasicMaterial ref={material} color={look.color} transparent opacity={base} />
    </mesh>
  )
}

/** Rendering interpolates toward the latest target only; game truth stays on the server. */
function PlayerFigure({ placement }: { placement: Placement }) {
  const ref = useRef<Group>(null)
  const [tx, , tz] = toScene(placement.x, placement.y)
  const eliminated = placement.status === "eliminated"

  useFrame((state, delta) => {
    const group = ref.current
    if (!group) return
    const k = Math.min(1, delta * 8)
    group.position.x += (tx - group.position.x) * k
    group.position.z += (tz - group.position.z) * k
    const walking = placement.motion === "move" && !eliminated
    // A small stride bounce and a forward lean while walking; lying down when eliminated.
    const bounce = walking ? Math.abs(Math.sin(state.clock.elapsedTime * 9)) * 0.03 : 0
    group.position.y = (eliminated ? 0.25 : 0.5) + bounce
    group.rotation.z = eliminated ? Math.PI / 2 : 0
    group.rotation.x = walking ? -0.22 : 0
  })

  return (
    <group ref={ref} position={[tx, 0.5, tz]}>
      <mesh castShadow>
        <capsuleGeometry args={[0.22, 0.6, 6, 12]} />
        <meshStandardMaterial
          color={STATUS_COLOR[placement.status]}
          emissive={placement.motion === "move" ? STATUS_COLOR[placement.status] : "#000000"}
          emissiveIntensity={0.35}
          opacity={placement.measured ? 1 : 0.75}
          transparent
        />
      </mesh>
    </group>
  )
}

export default function FieldView({
  placements,
  phase,
  mode,
  zoneState,
  radio,
  height = 420,
}: {
  placements: Placement[]
  phase: GamePhase
  mode: GameMode
  /** Build B: what the zone detector currently says. */
  zoneState: MotionState | LinkSummary["state"]
  /** The synthetic radio channel (landing demo); null when the source has no CSI. */
  radio: LabSummary | null
  height?: number
}) {
  const { widthM: w, lengthM: l, finishStartM } = SCENE
  const [cx, , cz] = toScene(w / 2, l / 2)
  const [, , startZ] = toScene(0, 0)
  const [, , finishZ] = toScene(0, (finishStartM + l) / 2)
  const [lampX, , lampZ] = toScene(w / 2, l + 0.6)

  return (
    <Canvas
      data-testid="field-canvas"
      camera={{ fov: 58, near: 0.1, far: 60 }}
      style={{ height, background: "#0b0b0d", borderRadius: 8 }}
    >
      <Camera />
      <ambientLight intensity={0.7} />
      <directionalLight position={[3, 8, 4]} intensity={1.1} />

      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[cx, 0, cz]}>
        <planeGeometry args={[w, l]} />
        <meshStandardMaterial color="#1f2937" />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[cx, 0.005, finishZ]}>
        <planeGeometry args={[w, l - finishStartM]} />
        <meshStandardMaterial color="#16a34a" opacity={0.45} transparent />
      </mesh>
      <mesh position={[cx, 0.01, startZ]}>
        <boxGeometry args={[w, 0.01, 0.08]} />
        <meshStandardMaterial color="#e4e4e7" />
      </mesh>

      <group position={[lampX, 0, lampZ]}>
        <mesh position={[0, 0.7, 0]}>
          <cylinderGeometry args={[0.05, 0.05, 1.4, 8]} />
          <meshStandardMaterial color="#3f3f46" />
        </mesh>
        <mesh position={[0, 1.6, 0]}>
          <sphereGeometry args={[0.35, 24, 24]} />
          <meshStandardMaterial
            color={lampColor(phase)}
            emissive={lampColor(phase)}
            emissiveIntensity={phase === "green" || phase.startsWith("red") ? 1.4 : 0}
          />
        </mesh>
      </group>

      {mode === "B" && radio && <ZoneGlow state={zoneState} />}
      {radio && <RadioLayer radio={radio} mode={mode} />}

      {placements.map((placement) => (
        <PlayerFigure key={placement.id} placement={placement} />
      ))}
    </Canvas>
  )
}
