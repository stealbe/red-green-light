import { memo, useMemo, useRef } from "react"
import { useFrame } from "@react-three/fiber"
import { CylinderGeometry, Quaternion, Vector3, type MeshBasicMaterial } from "three"
import type { V3 } from "./geometry"

/**
 * One unit cylinder shared by every beam: the length and the radius are applied as a scale, so a
 * beam that changes length (a person walking) costs nothing, instead of rebuilding a geometry and
 * its GPU buffers every update.
 */
const UNIT_CYLINDER = new CylinderGeometry(1, 1, 1, 6)
const UP = new Vector3(0, 1, 0)

/** A thin cylinder between two points, optionally pulsing (a radio path). */
export const Beam = memo(function Beam({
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
  const { position, quaternion, scale } = useMemo(() => {
    const a = new Vector3(...from)
    const b = new Vector3(...to)
    const direction = b.clone().sub(a)
    const length = direction.length()
    return {
      position: a.clone().add(b).multiplyScalar(0.5).toArray() as V3,
      quaternion: new Quaternion().setFromUnitVectors(UP, direction.normalize()),
      scale: [radius, length, radius] as V3,
    }
  }, [from, to, radius])

  useFrame((state) => {
    if (material.current && pulse > 0) {
      material.current.opacity =
        opacity + pulse * 0.5 * (1 + Math.sin(state.clock.elapsedTime * 14))
    }
  })

  return (
    <mesh
      geometry={UNIT_CYLINDER}
      dispose={null}
      position={position}
      quaternion={quaternion}
      scale={scale}
    >
      <meshBasicMaterial
        ref={material}
        color={color}
        transparent
        opacity={opacity}
        depthWrite={false}
      />
    </mesh>
  )
})
