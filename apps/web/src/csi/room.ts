import { LIGHT_SPEED } from "./constants"

/**
 * The simulated room. The static radio channel is computed from this geometry with the image
 * method (every first-order reflection off a wall, the floor or the ceiling), and the 3D view
 * draws exactly the same paths, so what you see bouncing around is what the numbers contain.
 */
export interface Vec3 {
  x: number
  y: number
  z: number
}

/** Metres. The play field (x 0..6, y 0..8) sits inside, with a margin around it. */
export const ROOM = { xMin: -1.0, xMax: 7.0, yMin: -1.0, yMax: 9.0, height: 3.0 } as const

/** The router (transmitter) and the receiver stand on shelves at the finish end of the room. */
export const TX: Vec3 = { x: -0.6, y: 8.6, z: 1.2 }
export const RX: Vec3 = { x: 6.6, y: 8.6, z: 1.2 }
/** Height at which a person reflects the signal (torso). */
export const TORSO_HEIGHT = 1.0

export type SurfaceKind = "wall" | "floor" | "ceiling"

interface Surface {
  id: string
  kind: SurfaceKind
  axis: "x" | "y" | "z"
  value: number
  /** Amplitude reflection coefficient. */
  gamma: number
}

export const SURFACES: readonly Surface[] = [
  { id: "wall-left", kind: "wall", axis: "x", value: ROOM.xMin, gamma: 0.6 },
  { id: "wall-right", kind: "wall", axis: "x", value: ROOM.xMax, gamma: 0.6 },
  { id: "wall-front", kind: "wall", axis: "y", value: ROOM.yMin, gamma: 0.6 },
  { id: "wall-back", kind: "wall", axis: "y", value: ROOM.yMax, gamma: 0.6 },
  { id: "floor", kind: "floor", axis: "z", value: 0, gamma: 0.5 },
  { id: "ceiling", kind: "ceiling", axis: "z", value: ROOM.height, gamma: 0.45 },
]

export interface RadioPath {
  id: string
  kind: "los" | SurfaceKind | "person"
  /** Polyline from the transmitter to the receiver (via the reflection point, if any). */
  points: Vec3[]
  /** Total path length, metres. */
  length: number
  /** Relative amplitude (the direct path is 1). */
  amplitude: number
}

const dist = (a: Vec3, b: Vec3) => Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z)

/** Propagation delay of a path in nanoseconds (for the explanation, not for the model). */
export const delayNs = (lengthM: number) => (lengthM / LIGHT_SPEED) * 1e9

function reflect(surface: Surface, losLength: number): RadioPath {
  // Mirror the transmitter across the surface: the reflected path is the straight line from the
  // image to the receiver, and it crosses the surface at the reflection point.
  const image: Vec3 = { ...TX }
  image[surface.axis] = 2 * surface.value - TX[surface.axis]
  const length = dist(image, RX)
  const t = (surface.value - image[surface.axis]) / (RX[surface.axis] - image[surface.axis])
  const point: Vec3 = {
    x: image.x + t * (RX.x - image.x),
    y: image.y + t * (RX.y - image.y),
    z: image.z + t * (RX.z - image.z),
  }
  return {
    id: surface.id,
    kind: surface.kind,
    points: [TX, point, RX],
    length,
    // Free-space spreading relative to the direct path, times the reflection loss.
    amplitude: surface.gamma * (losLength / length),
  }
}

const LOS_LENGTH = dist(TX, RX)

/** The direct path and the six first-order reflections of the empty room. */
export const STATIC_PATHS: readonly RadioPath[] = [
  { id: "los", kind: "los", points: [TX, RX], length: LOS_LENGTH, amplitude: 1 },
  ...SURFACES.map((surface) => reflect(surface, LOS_LENGTH)),
]

/** TX -> person -> RX. */
export function personPath(person: { x: number; y: number }, amplitude: number): RadioPath {
  const point: Vec3 = { x: person.x, y: person.y, z: TORSO_HEIGHT }
  return {
    id: "person",
    kind: "person",
    points: [TX, point, RX],
    length: dist(TX, point) + dist(point, RX),
    amplitude,
  }
}
