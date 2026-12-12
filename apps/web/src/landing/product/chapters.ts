/**
 * The choreography of the product story, as plain data and pure functions so that it can be tested
 * without WebGL. `stageAt(progress)` turns the scroll position into everything the scene needs:
 * where the camera is, how far the receiver is taken apart, whether the transmitter is on stage
 * and how strongly the radio link is drawn.
 *
 * Units are metres (the models' own). The receiver stands at the origin, the transmitter beside it.
 */

export type Vec3 = readonly [number, number, number]

export type LightMode = "cycle" | "green" | "red" | "off"
export type LightState = "green" | "red" | "off"

export interface Stage {
  camera: Vec3
  look: Vec3
  /** 0 = assembled, 1 = lenses and visors apart, 2 = housing apart too. */
  explode: number
  /** 0 = the transmitter is away, 1 = it stands beside the receiver. */
  node: number
  /** 0 = no radio link drawn, 1 = fully drawn. */
  link: number
  /** 0 = the receiver stands at the origin, 1 = it has stepped out of the picture (to the left). */
  rxAway: number
}

type Pose = Pick<Stage, "camera" | "look">

export interface Chapter extends Stage {
  id: "intro" | "light" | "shell" | "inside" | "node" | "system"
  /** Which poster stands in for the scene when 3D is off. */
  poster: "rx" | "rxInside" | "tx"
}

/** Where the transmitter stands relative to the receiver once it is on stage. */
export const NODE_X = 0.27
/** How far the receiver steps aside (to the left) while the transmitter is the subject. */
export const RX_AWAY_X = 0.7
/** Where the transmitter waits (far out of every camera) before it comes on stage. */
export const NODE_AWAY_X = 1.2

export const CHAPTERS: readonly Chapter[] = [
  {
    id: "intro",
    poster: "rx",
    camera: [0.2, 0.15, 0.44],
    look: [0, 0.085, 0],
    explode: 0,
    node: 0,
    link: 0,
    rxAway: 0,
  },
  {
    id: "light",
    poster: "rx",
    camera: [0.1, 0.105, 0.285],
    look: [0, 0.09, 0.025],
    explode: 0,
    node: 0,
    link: 0,
    rxAway: 0,
  },
  {
    id: "shell",
    poster: "rxInside",
    camera: [0.4, 0.15, 0.42],
    look: [0, 0.09, 0.05],
    explode: 1,
    node: 0,
    link: 0,
    rxAway: 0,
  },
  {
    id: "inside",
    poster: "rxInside",
    // from behind: the rear cover has left, so the boards and the cells face the viewer
    camera: [-0.3, 0.25, -0.66],
    look: [0, 0.115, -0.01],
    explode: 2,
    node: 0,
    link: 0,
    rxAway: 0,
  },
  {
    id: "node",
    poster: "tx",
    camera: [NODE_X + 0.17, 0.2, 0.42],
    look: [NODE_X, 0.115, 0],
    explode: 0,
    node: 1,
    link: 0,
    rxAway: 1,
  },
  {
    id: "system",
    poster: "tx",
    camera: [NODE_X / 2 + 0.02, 0.2, 0.92],
    look: [NODE_X / 2, 0.125, 0],
    explode: 0,
    node: 1,
    link: 1,
    rxAway: 0,
  },
]

export const CHAPTER_COUNT = CHAPTERS.length

const clamp01 = (x: number) => Math.min(1, Math.max(0, x))
const smooth = (x: number) => x * x * (3 - 2 * x)
const mix = (a: number, b: number, t: number) => a + (b - a) * t
const mixVec = (a: Vec3, b: Vec3, t: number): Vec3 => [
  mix(a[0], b[0], t),
  mix(a[1], b[1], t),
  mix(a[2], b[2], t),
]

/** The camera as seen from the point it looks at: distance, angle around (azimuth), elevation. */
function toOrbit(camera: Vec3, look: Vec3) {
  const dx = camera[0] - look[0]
  const dy = camera[1] - look[1]
  const dz = camera[2] - look[2]
  const radius = Math.hypot(dx, dy, dz)
  return { radius, azimuth: Math.atan2(dx, dz), elevation: Math.asin(dy / radius) }
}

/**
 * Moves the camera from one chapter's pose to the next ALONG AN ARC around the point of interest,
 * the short way round. Mixing the two positions in a straight line would cut across the model
 * whenever the views are on opposite sides (front -> back), flying through the parts that have
 * just been taken apart.
 */
function mixCamera(a: Pose, b: Pose, t: number): { camera: Vec3; look: Vec3 } {
  const look = mixVec(a.look, b.look, t)
  const from = toOrbit(a.camera, a.look)
  const to = toOrbit(b.camera, b.look)
  let turn = to.azimuth - from.azimuth
  if (turn > Math.PI) turn -= 2 * Math.PI
  if (turn < -Math.PI) turn += 2 * Math.PI
  const azimuth = from.azimuth + turn * t
  const elevation = mix(from.elevation, to.elevation, t)
  const radius = mix(from.radius, to.radius, t)
  const flat = radius * Math.cos(elevation)
  return {
    look,
    camera: [
      look[0] + flat * Math.sin(azimuth),
      look[1] + radius * Math.sin(elevation),
      look[2] + flat * Math.cos(azimuth),
    ],
  }
}

/** Index of the chapter the page should show text for at this scroll position. */
export function chapterAt(progress: number): number {
  return Math.min(CHAPTER_COUNT - 1, Math.max(0, Math.floor(clamp01(progress) * CHAPTER_COUNT)))
}

/**
 * Each chapter owns an equal slice of the scroll. Inside a slice the scene rests on that chapter's
 * pose; the move to the next one happens around the boundary (the middle half of the distance
 * between two resting points), eased, so the picture is steady while you read.
 */
export function stageAt(progress: number): Stage {
  const u = clamp01(progress) * CHAPTER_COUNT - 0.5 // chapter k rests at u = k
  const lo = Math.min(CHAPTER_COUNT - 1, Math.max(0, Math.floor(u)))
  const hi = Math.min(CHAPTER_COUNT - 1, lo + 1)
  const t = lo === hi ? 0 : smooth(clamp01((u - lo - 0.25) / 0.5))
  const a = CHAPTERS[lo]
  const b = CHAPTERS[hi]
  return {
    ...mixCamera(a, b, t),
    explode: mix(a.explode, b.explode, t),
    node: mix(a.node, b.node, t),
    link: mix(a.link, b.link, t),
    rxAway: mix(a.rxAway, b.rxAway, t),
  }
}

/**
 * Has the scene (the eased values the camera and the parts follow) reached where the scroll wants
 * it? While it has not, frames are needed; once it has, the picture is still and nothing has to be
 * drawn at all. The tolerances are far below anything visible (0.1 mm, one thousandth of a step).
 */
export function stageSettled(current: Stage, target: Stage): boolean {
  const near = (a: Vec3, b: Vec3) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) < 1e-4
  return (
    near(current.camera, target.camera) &&
    near(current.look, target.look) &&
    Math.abs(current.explode - target.explode) < 1e-3 &&
    Math.abs(current.node - target.node) < 1e-3 &&
    Math.abs(current.link - target.link) < 1e-3 &&
    Math.abs(current.rxAway - target.rxAway) < 1e-3
  )
}

/** How lit each lens should be for a state of the light (0..1). */
export function lensTargets(light: LightState): { red: number; green: number } {
  return { red: light === "red" ? 1 : 0, green: light === "green" ? 1 : 0 }
}

/** Seconds of green, then of red, in the automatic cycle of the lights. */
export const GREEN_SECONDS = 3.2
export const RED_SECONDS = 2.2

/** What the lights show `seconds` after the scene started, in the automatic cycle. */
export function cycleState(seconds: number): LightState {
  const phase =
    ((seconds % (GREEN_SECONDS + RED_SECONDS)) + GREEN_SECONDS + RED_SECONDS) %
    (GREEN_SECONDS + RED_SECONDS)
  return phase < GREEN_SECONDS ? "green" : "red"
}

export function lightState(mode: LightMode, seconds: number): LightState {
  return mode === "cycle" ? cycleState(seconds) : mode
}

export interface Part {
  /** Name of the node in the glTF. */
  name: string
  /** Direction of the move (metres per unit of `explode`, along each axis). */
  move: Vec3
  /** The part starts moving when `explode` passes `from` and has arrived at `from + 1`. */
  from: 0 | 1
}

/**
 * How the receiver comes apart. Front is +z. The visors, lenses, flanges and reflectors slide
 * forward out of the front panel first; then the housing lifts off and the rear cover leaves, which
 * shows the boards and the cells.
 */
export const RX_PARTS: readonly Part[] = [
  { name: "visor_red", move: [0, 0, 0.12], from: 0 },
  { name: "visor_green", move: [0, 0, 0.12], from: 0 },
  // the screws that hold a visor travel with it
  { name: "light_red_screws", move: [0, 0, 0.12], from: 0 },
  { name: "light_green_screws", move: [0, 0, 0.12], from: 0 },
  { name: "lens_red", move: [0, 0, 0.085], from: 0 },
  { name: "lens_green", move: [0, 0, 0.085], from: 0 },
  { name: "flange_red", move: [0, 0, 0.055], from: 0 },
  { name: "flange_green", move: [0, 0, 0.055], from: 0 },
  { name: "reflector_red", move: [0, 0, 0.028], from: 0 },
  { name: "reflector_green", move: [0, 0, 0.028], from: 0 },
  { name: "body", move: [0, 0.12, 0], from: 1 },
  { name: "handle", move: [0, 0.12, 0], from: 1 },
  { name: "controls", move: [0, 0.12, 0], from: 1 },
  { name: "rear_cover", move: [0.17, 0, -0.07], from: 1 },
  { name: "partition", move: [0, 0, -0.05], from: 1 },
  { name: "cell_bar", move: [0, 0, -0.03], from: 1 },
]

/** Fraction (0..1, eased) of a part's travel at this `explode` value. */
export function partProgress(part: Pick<Part, "from">, explode: number): number {
  return smooth(clamp01(explode - part.from))
}

/**
 * The screws of the housing are one merged mesh in the model, so they cannot follow the parts they
 * hold. While only the optics come out (explode up to 1) the housing is still together and its
 * screws are where they belong; they are hidden when the housing itself comes apart (above 1),
 * since loose they would hang in the air. (Screws that belong to a moving part are parts of their
 * own, see RX_PARTS.)
 */
export function screwScale(explode: number): number {
  return 1 - smooth(clamp01((explode - 1) / 0.3))
}
