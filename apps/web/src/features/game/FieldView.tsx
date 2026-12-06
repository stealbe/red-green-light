import { Canvas, useFrame, useThree } from "@react-three/fiber"
import { useEffect, useRef } from "react"
import type { Group, MeshBasicMaterial } from "three"
import type { LabSummary, LinkSummary } from "@/csi/lab"
import { ROOM } from "@/csi/room"
import type { GameMode, GamePhase, MotionState, PlayerStatus } from "@/types/contracts"
import { SCENE, toScene, type Placement } from "./scene"
import { RadioWaves } from "./three/RadioWaves"
import { RoomShell } from "./three/RoomShell"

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

function zoneColor(state: MotionState | LinkSummary["state"]): string {
  if (state === "move") return "#fb923c"
  if (state === "unknown") return "#facc15"
  if (state === "calibrating") return "#71717a"
  return "#2dd4bf"
}

/** Looks into the room from the open front side, a little above the start line. */
function Camera() {
  const camera = useThree((s) => s.camera)
  useEffect(() => {
    camera.position.set(SCENE.widthM / 2, 5.6, 6.3)
    camera.lookAt(SCENE.widthM / 2, 0.6, -SCENE.lengthM / 2 - 0.3)
  }, [camera])
  return null
}

/** Build B: the whole play area as one "zone" that glows while it senses motion. */
function ZoneGlow({ state }: { state: MotionState | LinkSummary["state"] }) {
  const material = useRef<MeshBasicMaterial>(null)
  const { widthM: w, lengthM: l } = SCENE
  const [cx, , cz] = toScene(w / 2, l / 2)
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
      <meshBasicMaterial ref={material} color={zoneColor(state)} transparent opacity={base} />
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
  height = 460,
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
  const [lampX, , lampZ] = toScene(w / 2, ROOM.yMax - 0.5)

  return (
    <Canvas
      data-testid="field-canvas"
      camera={{ fov: 52, near: 0.1, far: 80 }}
      style={{ height, background: "#0b0b0d", borderRadius: 8 }}
    >
      <Camera />
      <ambientLight intensity={0.75} />
      <directionalLight position={[3, 8, 4]} intensity={1.0} />

      <RoomShell />

      {/* the play field on the floor */}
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
      {radio && <RadioWaves radio={radio} mode={mode} />}

      {placements.map((placement) => (
        <PlayerFigure key={placement.id} placement={placement} />
      ))}
    </Canvas>
  )
}
