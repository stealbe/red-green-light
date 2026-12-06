import { useMemo, useRef } from "react"
import { useFrame } from "@react-three/fiber"
import { Quaternion, Vector3, type MeshBasicMaterial } from "three"
import type { V3 } from "./geometry"

/** A thin cylinder between two points, optionally pulsing (a radio path). */
export function Beam({
  from,
  to,
  color,
  opacity,
  pulse = 0,
  radius = 0.02,
}: {
  from: V3
  to: V3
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
      position: a.clone().add(b).multiplyScalar(0.5).toArray() as V3,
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
      <meshBasicMaterial
        ref={material}
        color={color}
        transparent
        opacity={opacity}
        depthWrite={false}
      />
    </mesh>
  )
}
