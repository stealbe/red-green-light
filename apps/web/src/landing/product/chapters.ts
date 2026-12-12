/**
 * The choreography of the product story, as plain data and pure functions so that it can be tested
 * without WebGL. `stageAt(progress)` turns the scroll position into everything the scene needs:
 * where the camera is, how far each device is taken apart, whether the transmitter is on stage and
 * how strongly the radio link is drawn.
 *
 * How the parts move is not here: it is the "explode" animation inside the models, made in
 * design/blender/explode (rlgl_explode.blend). The page only says how far along it is. The camera
 * of each chapter comes from cameras.json, which that .blend can also edit.
 *
 * Units are metres (the models' own). The receiver stands at the origin, the transmitter beside it.
 */
import cameraFile from "./cameras.json"

export type Vec3 = readonly [number, number, number]

export type LightMode = "cycle" | "green" | "red" | "off"
export type LightState = "green" | "red" | "off"

export interface Pose {
  camera: Vec3
  look: Vec3
}

export interface Stage extends Pose {
  /**
   * Time in the receiver's explode animation: 0 assembled, 1 the optics are out, 2 the rear is
   * open and the body is lifted off the front panel (the optics are back in place).
   */
  explode: number
  /** Time in the transmitter's explode animation: 0 assembled, 1 taken apart. */
  txExplode: number
  /** 0 = the transmitter is away, 1 = it stands beside the receiver. */
  node: number
  /** 0 = no radio link drawn, 1 = fully drawn. */
  link: number
  /** 0 = the receiver stands at the origin, 1 = it has stepped out of the picture (to the left). */
  rxAway: number
}

export type ChapterId = "intro" | "light" | "shell" | "inside" | "node" | "system"

export interface Chapter extends Stage {
  id: ChapterId
  /** Which poster stands in for the scene when 3D is off. */
  poster: "rx" | "rxInside" | "tx"
  /**
   * Where the camera ends while you read this chapter: it moves from `camera` to here as you
   * scroll through the chapter, around the subject, so that every part is seen. None: it stays.
   */
  sweep?: Pose
  /**
   * The transmitter is taken apart WHILE you read this chapter: from this value at the start of
   * the reading part to `txExplode` at 60 % of it (as you scroll, the camera going round it).
   */
  txExplodeFrom?: number
}

/** How far into a chapter's reading part its own movement (e.g. `txExplodeFrom`) is finished. */
const OPENED_AT = 0.6

/** Where the transmitter stands relative to the receiver once it is on stage. */
export const NODE_X = 0.27
/** How far the receiver steps aside (to the left) while the transmitter is the subject. */
export const RX_AWAY_X = 0.7
/** Where the transmitter waits (far out of every camera) before it comes on stage. */
export const NODE_AWAY_X = 1.2
/** Lengths of the two animations in the models (explode units). */
export const RX_EXPLODE_END = 2
export const TX_EXPLODE_END = 1

type CameraEntry = {
  camera: number[]
  look: number[]
  sweep?: { camera: number[]; look: number[] }
}

function vec(values: number[], where: string): Vec3 {
  if (values.length !== 3 || !values.every(Number.isFinite)) {
    throw new Error(`cameras.json: ${where} must be three numbers`)
  }
  return [values[0], values[1], values[2]]
}

function poseOf(id: ChapterId): Pick<Chapter, "camera" | "look" | "sweep"> {
  const entry = (cameraFile as Record<string, CameraEntry | undefined>)[id]
  if (!entry) throw new Error(`cameras.json has no camera for the chapter "${id}"`)
  return {
    camera: vec(entry.camera, `${id}.camera`),
    look: vec(entry.look, `${id}.look`),
    ...(entry.sweep && {
      sweep: {
        camera: vec(entry.sweep.camera, `${id}.sweep.camera`),
        look: vec(entry.sweep.look, `${id}.sweep.look`),
      },
    }),
  }
}

const still = { explode: 0, txExplode: 0, node: 0, link: 0, rxAway: 0 }

export const CHAPTERS: readonly Chapter[] = [
  { id: "intro", poster: "rx", ...still, ...poseOf("intro") },
  { id: "light", poster: "rx", ...still, ...poseOf("light") },
  { id: "shell", poster: "rxInside", ...still, explode: 1, ...poseOf("shell") },
  { id: "inside", poster: "rxInside", ...still, explode: 2, ...poseOf("inside") },
  {
    id: "node",
    poster: "tx",
    ...still,
    txExplode: 1,
    txExplodeFrom: 0,
    node: 1,
    rxAway: 1,
    ...poseOf("node"),
  },
  { id: "system", poster: "tx", ...still, node: 1, link: 1, ...poseOf("system") },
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
 * Moves the camera from one pose to another ALONG AN ARC around the point of interest, the short
 * way round. Mixing the two positions in a straight line would cut across the model whenever the
 * views are on opposite sides (front -> back), flying through the parts that have just come apart.
 */
export function mixCamera(a: Pose, b: Pose, t: number): Pose {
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

/** `t` eased within the part [from, to] of a move (0 before it, 1 after it). */
const within = (t: number, from: number, to: number) => smooth(clamp01((t - from) / (to - from)))

/** The whole stage of a chapter, `s` (0..1) of the way through its reading part. */
function chapterStage(chapter: Chapter, s: number): Stage {
  const pose = chapter.sweep
    ? mixCamera(chapter, chapter.sweep, smooth(clamp01(s)))
    : { camera: chapter.camera, look: chapter.look }
  const txExplode =
    chapter.txExplodeFrom === undefined
      ? chapter.txExplode
      : mix(chapter.txExplodeFrom, chapter.txExplode, within(s, 0, OPENED_AT))
  return {
    ...pose,
    explode: chapter.explode,
    txExplode,
    node: chapter.node,
    link: chapter.link,
    rxAway: chapter.rxAway,
  }
}

/** Index of the chapter the page should show text for at this scroll position. */
export function chapterAt(progress: number): number {
  return Math.min(CHAPTER_COUNT - 1, Math.max(0, Math.floor(clamp01(progress) * CHAPTER_COUNT)))
}

/**
 * Each chapter owns an equal slice of the scroll. The middle half of a slice is for reading: the
 * scene rests (or, in a chapter with a `sweep`, the camera goes round the subject as you scroll,
 * and a chapter with `txExplodeFrom` takes the transmitter apart); the move to the next chapter
 * happens around the boundary, eased.
 *
 * A device that leaves or enters the picture is taken apart or put together only while it is out
 * of it: going through the animation backwards on the way would show the optics coming out again.
 */
export function stageAt(progress: number): Stage {
  const u = clamp01(progress) * CHAPTER_COUNT - 0.5 // chapter k is read from u = k - 0.25 to k + 0.25
  const lo = Math.min(CHAPTER_COUNT - 1, Math.max(0, Math.floor(u)))
  const hi = Math.min(CHAPTER_COUNT - 1, lo + 1)
  const raw = lo === hi ? 0 : clamp01((u - lo - 0.25) / 0.5)
  if (raw <= 0) return chapterStage(CHAPTERS[lo], (u - lo + 0.25) / 0.5)
  if (raw >= 1) return chapterStage(CHAPTERS[hi], (u - hi + 0.25) / 0.5)

  const t = smooth(raw)
  const a = chapterStage(CHAPTERS[lo], 1) // where the chapter we leave ends
  const b = chapterStage(CHAPTERS[hi], 0) // where the next one starts
  // the receiver: while it walks out, it is put together only at the far end of the walk (and
  // taken apart at the start of the walk back in)
  const rxT =
    b.rxAway > a.rxAway ? within(raw, 0.8, 1) : b.rxAway < a.rxAway ? within(raw, 0, 0.2) : t
  // The transmitter walks in from the right only once the camera (which swings round that side
  // from the back of the receiver) has passed it; out the same way on the way back.
  const nodeT = b.node > a.node ? within(raw, 0.55, 1) : b.node < a.node ? within(raw, 0, 0.45) : t
  return {
    ...mixCamera(a, b, t),
    explode: mix(a.explode, b.explode, rxT),
    txExplode: mix(a.txExplode, b.txExplode, t),
    node: mix(a.node, b.node, nodeT),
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
    Math.abs(current.txExplode - target.txExplode) < 1e-3 &&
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
