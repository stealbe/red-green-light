import { COLS, N_SUB, T_MOVE, T_STILL } from "@/csi/constants"
import type { LinkView } from "@/csi/lab"

type Rgb = readonly [number, number, number]

const BACKGROUND: Rgb = [12, 12, 14]
const ORANGE: Rgb = [251, 146, 60]
const BLUE: Rgb = [59, 130, 246]

/** Detector state colours, indexed by the lab's state code (still, move, unknown, calibrating). */
export const STATE_RGB: readonly Rgb[] = [
  [45, 212, 191],
  [251, 146, 60],
  [250, 204, 21],
  [113, 113, 122],
]
/** Game phase colours, indexed by phase code (idle, countdown, green, red_grace, red, finished). */
export const PHASE_RGB: readonly Rgb[] = [
  [82, 82, 91],
  [113, 113, 122],
  [34, 197, 94],
  [245, 158, 11],
  [239, 68, 68],
  [161, 161, 170],
]

const css = (rgb: Rgb, alpha = 1) => `rgba(${rgb[0]},${rgb[1]},${rgb[2]},${alpha})`
/** Translucent game-phase band colours behind the score line (built once). */
const PHASE_BAND = PHASE_RGB.map((rgb) => css(rgb, 0.18))
export const stateCss = (code: number, alpha = 1) => css(STATE_RGB[code] ?? STATE_RGB[3], alpha)

// ------------------------------------------------------------------------------- waterfall

const STRIP_ROWS = 3
const GAP_ROWS = 1
/** Rows of the waterfall image: the subcarriers, then a state strip and a game-phase strip. */
export const WATERFALL_ROWS = N_SUB + GAP_ROWS + STRIP_ROWS + GAP_ROWS + STRIP_ROWS

let offscreen: HTMLCanvasElement | null = null
let image: ImageData | null = null
let pixels: Uint32Array | null = null

/** Pack an RGB colour into the pixel word of an ImageData buffer (little-endian: ABGR). */
const LITTLE_ENDIAN = new Uint8Array(new Uint32Array([0x0a0b0c0d]).buffer)[0] === 0x0d
function pack([r, g, b]: Rgb): number {
  return LITTLE_ENDIAN
    ? ((255 << 24) | (b << 16) | (g << 8) | r) >>> 0
    : ((r << 24) | (g << 16) | (b << 8) | 255) >>> 0
}

function mix(a: Rgb, b: Rgb, t: number): Rgb {
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]
}

/**
 * Colour of a deviation of strength 0..1 (index 0..255): the ramp is computed once, so painting a
 * pixel is a table read instead of a power function and a fresh array (31 000 of them per frame).
 */
const LEVELS = 256
const RAMP_UP = Array.from({ length: LEVELS }, (_, i) =>
  pack(mix(BACKGROUND, ORANGE, Math.pow(i / (LEVELS - 1), 0.7))),
)
const RAMP_DOWN = Array.from({ length: LEVELS }, (_, i) =>
  pack(mix(BACKGROUND, BLUE, Math.pow(i / (LEVELS - 1), 0.7))),
)
const BACKGROUND_WORD = pack(BACKGROUND)
const STATE_WORDS = STATE_RGB.map(pack)
const PHASE_WORDS = PHASE_RGB.map(pack)

/** Column index of the sample `age` steps before the newest one, or -1 when there is none yet. */
function columnAt(view: LinkView, age: number): number {
  if (age >= view.written) return -1
  return (view.head - 1 - age + 2 * COLS) % COLS
}

/**
 * Subcarrier x time image. Each column is one measurement; the colour is the deviation of a
 * subcarrier's amplitude from its recent average (orange up, blue down, dark = no change).
 * Below it: what the detector decided (state strip) and what the game was doing (phase strip).
 */
export function drawWaterfall(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  view: LinkView,
): void {
  if (!offscreen || !image || !pixels) {
    offscreen = document.createElement("canvas")
    offscreen.width = COLS
    offscreen.height = WATERFALL_ROWS
    // One buffer, reused for every frame: no per-frame allocation, no garbage to collect.
    image = offscreen.getContext("2d")!.createImageData(COLS, WATERFALL_ROWS)
    pixels = new Uint32Array(image.data.buffer)
  }
  const off = offscreen.getContext("2d")!
  pixels.fill(BACKGROUND_WORD)

  const stateRow = N_SUB + GAP_ROWS
  const phaseRow = stateRow + STRIP_ROWS + GAP_ROWS
  for (let x = 0; x < COLS; x++) {
    const column = columnAt(view, COLS - 1 - x)
    if (column < 0) continue
    for (let k = 0; k < N_SUB; k++) {
      const deviation = view.heat[column * N_SUB + k]
      const level = Math.round(Math.min(1, Math.abs(deviation)) * (LEVELS - 1))
      pixels[(N_SUB - 1 - k) * COLS + x] = deviation >= 0 ? RAMP_UP[level] : RAMP_DOWN[level]
    }
    const state = STATE_WORDS[view.stateHist[column]] ?? STATE_WORDS[3]
    const phase = PHASE_WORDS[view.phaseHist[column]] ?? PHASE_WORDS[0]
    for (let r = 0; r < STRIP_ROWS; r++) {
      pixels[(stateRow + r) * COLS + x] = state
      pixels[(phaseRow + r) * COLS + x] = phase
    }
  }
  off.putImageData(image, 0, 0)
  ctx.imageSmoothingEnabled = false
  ctx.clearRect(0, 0, width, height)
  ctx.drawImage(offscreen, 0, 0, width, height)
}

// -------------------------------------------------------------------------------- spectrum

/** Amplitude of every subcarrier right now against the empty-room baseline. */
export function drawSpectrum(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  view: LinkView,
  stateCode: number,
): void {
  ctx.clearRect(0, 0, width, height)
  let min = Infinity
  let max = -Infinity
  for (let k = 0; k < N_SUB; k++) {
    min = Math.min(min, view.baselineMean[k], view.frame[k])
    max = Math.max(max, view.baselineMean[k], view.frame[k])
  }
  if (!Number.isFinite(min) || max - min < 1e-6) return
  const pad = (max - min) * 0.12
  min -= pad
  max += pad
  const x = (k: number) => (k / (N_SUB - 1)) * (width - 8) + 4
  const y = (value: number) => height - 4 - ((value - min) / (max - min)) * (height - 8)

  ctx.strokeStyle = "rgba(63,63,70,0.7)"
  ctx.lineWidth = 1
  for (let i = 1; i < 4; i++) {
    ctx.beginPath()
    ctx.moveTo(0, (height * i) / 4)
    ctx.lineTo(width, (height * i) / 4)
    ctx.stroke()
  }
  const line = (values: ArrayLike<number>, style: string, lineWidth: number) => {
    ctx.beginPath()
    for (let k = 0; k < N_SUB; k++) {
      if (k === 0) ctx.moveTo(x(k), y(values[k]))
      else ctx.lineTo(x(k), y(values[k]))
    }
    ctx.strokeStyle = style
    ctx.lineWidth = lineWidth
    ctx.stroke()
  }
  line(view.baselineMean, "rgba(161,161,170,0.8)", 1.5)
  line(view.frame, stateCss(stateCode), 2)
}

// ---------------------------------------------------------------------------- score timeline

const SCORE_MIN = Math.log10(0.5)
const SCORE_MAX = Math.log10(400)

/** y position (0 = top) of a score on the logarithmic axis, as a 0..1 fraction. */
export function scoreFraction(score: number): number {
  const log = Math.log10(Math.max(score, 0.5))
  return 1 - (Math.min(Math.max(log, SCORE_MIN), SCORE_MAX) - SCORE_MIN) / (SCORE_MAX - SCORE_MIN)
}

/** The motion score over time with the MOVE / STILL thresholds and the game phase behind it. */
export function drawScore(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  view: LinkView,
): void {
  ctx.clearRect(0, 0, width, height)
  const colWidth = width / COLS
  // phase bands: one rectangle per run of the same phase, not one per column
  let runStart = -1
  let runPhase = -1
  const flushRun = (end: number) => {
    if (runStart < 0) return
    ctx.fillStyle = PHASE_BAND[runPhase] ?? PHASE_BAND[0]
    ctx.fillRect(runStart * colWidth, 0, (end - runStart) * colWidth + 0.5, height)
  }
  for (let x = 0; x < COLS; x++) {
    const column = columnAt(view, COLS - 1 - x)
    const phase = column < 0 ? -1 : view.phaseHist[column]
    if (phase !== runPhase) {
      flushRun(x)
      runStart = phase < 0 ? -1 : x
      runPhase = phase
    }
  }
  flushRun(COLS)
  // thresholds
  ctx.setLineDash([5, 4])
  ctx.lineWidth = 1
  for (const [threshold, code] of [
    [T_MOVE, 1],
    [T_STILL, 0],
  ] as const) {
    ctx.strokeStyle = stateCss(code, 0.8)
    ctx.beginPath()
    ctx.moveTo(0, scoreFraction(threshold) * height)
    ctx.lineTo(width, scoreFraction(threshold) * height)
    ctx.stroke()
  }
  ctx.setLineDash([])
  // score line, coloured by what the detector decided at that moment
  ctx.lineWidth = 2
  // Segments are grouped by colour and stroked once per colour (4 strokes, not ~600).
  const buckets = [new Path2D(), new Path2D(), new Path2D(), new Path2D()]
  let px = 0
  let py = 0
  let havePrevious = false
  for (let x = 0; x < COLS; x++) {
    const column = columnAt(view, COLS - 1 - x)
    if (column < 0 || view.stateHist[column] === 3) {
      havePrevious = false
      continue
    }
    const cx = x * colWidth
    const cy = scoreFraction(view.scoreHist[column]) * height
    if (havePrevious) {
      const bucket = buckets[view.stateHist[column]] ?? buckets[3]
      bucket.moveTo(px, py)
      bucket.lineTo(cx, cy)
    }
    px = cx
    py = cy
    havePrevious = true
  }
  buckets.forEach((path, code) => {
    ctx.strokeStyle = stateCss(code)
    ctx.stroke(path)
  })
}
