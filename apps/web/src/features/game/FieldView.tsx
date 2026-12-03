import { Canvas, useFrame, useThree } from "@react-three/fiber"
import { useEffect, useRef } from "react"
import type { Group } from "three"
import type { GamePhase, PlayerStatus } from "@/types/contracts"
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

function Camera() {
  const camera = useThree((s) => s.camera)
  useEffect(() => {
    camera.position.set(SCENE.widthM / 2, 6.5, 5)
    camera.lookAt(SCENE.widthM / 2, 0, -SCENE.lengthM / 2)
  }, [camera])
  return null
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
    const bob =
      placement.motion === "move" && !eliminated
        ? Math.abs(Math.sin(state.clock.elapsedTime * 9)) * 0.1
        : 0
    group.position.y = (eliminated ? 0.25 : 0.5) + bob
    group.rotation.z = eliminated ? Math.PI / 2 : 0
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
}: {
  placements: Placement[]
  phase: GamePhase
}) {
  const { widthM: w, lengthM: l, finishStartM } = SCENE
  const [cx, , cz] = toScene(w / 2, l / 2)
  const [, , startZ] = toScene(0, 0)
  const [, , finishZ] = toScene(0, (finishStartM + l) / 2)
  const [lampX, , lampZ] = toScene(w / 2, l + 0.6)

  return (
    <Canvas
      data-testid="field-canvas"
      camera={{ fov: 50, near: 0.1, far: 60 }}
      style={{ height: 320, background: "#0b0b0d", borderRadius: 8 }}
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

      {placements.map((placement) => (
        <PlayerFigure key={placement.id} placement={placement} />
      ))}
    </Canvas>
  )
}
