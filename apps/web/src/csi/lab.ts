import { createRng, type Rng } from "@/engine/rng"
import { SCENE } from "@/features/game/scene"
import {
  makeStaticChannel,
  measureAmplitudes,
  pathLength,
  type Reflector,
  type StaticChannel,
} from "./channel"
import {
  BREATH_AMPLITUDE_M,
  BREATH_HZ,
  CALIBRATION_MS,
  COLS,
  DECISION_EVERY,
  INTERFERENCE_FACTORS,
  LANE_IDS,
  N_SUB,
  NOISE_SIGMA,
  PERSON_AMPLITUDE,
  STEP_MS,
  WALK_SPEED_MS,
} from "./constants"
import { Calibrator, MotionDetector, classify, type DetectorState } from "./detector"

/** Codes stored per history column (the waterfall and the score timeline colour by them). */
export const STATE_STILL = 0
export const STATE_MOVE = 1
export const STATE_UNKNOWN = 2
export const STATE_CALIBRATING = 3
/** 0 idle, 1 countdown, 2 green, 3 red_grace, 4 red, 5 finished */
export type PhaseCode = 0 | 1 | 2 | 3 | 4 | 5

const STATE_CODE: Record<DetectorState, number> = {
  still: STATE_STILL,
  move: STATE_MOVE,
  unknown: STATE_UNKNOWN,
}

/** Time constant of the "recent average" used for the waterfall: ~0.5 s at 100 Hz. */
const EMA_ALPHA = 0.02

/** The longest stretch simulated in one call; a sleeping tab must not replay minutes of samples. */
const MAX_CATCH_UP_MS = 250

/** How often subscribers are notified (and the snapshot rebuilt). */
const REFRESH_MS = 100

export interface Decision {
  laneId: string
  state: DetectorState
  score: number
  x: number
  y: number
  atMs: number
}

export interface LinkSummary {
  id: string
  state: DetectorState | "calibrating"
  score: number
  x: number
  y: number
  moving: boolean
}

/** Immutable snapshot refreshed ten times a second; safe to hand to React. */
export interface LabSummary {
  version: number
  calibrated: boolean
  /** 0..1 */
  calibrationProgress: number
  noiseVariance: number
  interference: number
  links: LinkSummary[]
}

/** Raw history of one link for the canvas views (read-only for consumers). */
export interface LinkView {
  heat: Float32Array
  scoreHist: Float32Array
  stateHist: Uint8Array
  phaseHist: Uint8Array
  baselineMean: Float32Array
  frame: Float32Array
  noiseVariance: number
  /** Index of the next column to write; the newest column is head - 1. */
  head: number
  /** Number of valid columns (up to COLS). */
  written: number
  calibrated: boolean
}

interface Person {
  x: number
  y: number
  dir: 1 | -1
  moving: boolean
}

class Link implements LinkView {
  readonly id: string
  readonly room: StaticChannel
  readonly rng: Rng
  readonly detector = new MotionDetector()
  readonly calibrator = new Calibrator()
  readonly heat = new Float32Array(COLS * N_SUB)
  readonly scoreHist = new Float32Array(COLS)
  readonly stateHist = new Uint8Array(COLS)
  readonly phaseHist = new Uint8Array(COLS)
  readonly frame = new Float32Array(N_SUB)
  readonly breathPhase: number
  /** Slow moving average per subcarrier: what the channel "normally" looks like right now. */
  readonly ema = new Float32Array(N_SUB)
  emaReady = false
  baselineMean: Float32Array = new Float32Array(N_SUB)
  noiseVariance = 1e-4
  calibrated = false
  active = false
  /** Frozen for the rest of the round (eliminated or finished). */
  locked = false
  head = 0
  written = 0
  samples = 0
  lastScore = 0
  lastState: DetectorState = "still"
  readonly person: Person = { x: SCENE.widthM / 2, y: 0, dir: 1, moving: false }

  constructor(id: string, seed: number) {
    this.id = id
    this.room = makeStaticChannel(seed)
    this.rng = createRng(seed + 1)
    this.breathPhase = (seed % 628) / 100
  }
}

export interface LabOptions {
  seed?: number
  /** Realtime length of the empty-room calibration; 0 calibrates instantly (tests). */
  calibrationMs?: number
}

/**
 * Synthetic radio-channel laboratory: a room with a router and a receiver, one simulated person
 * per lane, a CSI measurement every 10 ms, and an explainable motion detector on top. Driven by
 * `advance(nowMs)`; no timers and no I/O, so it is fully deterministic and testable.
 *
 * Teaching model only: the numbers are synthetic and prove nothing about real-world accuracy.
 */
export class CsiLab {
  private readonly links = new Map<string, Link>()
  private readonly calibrationSamples: number
  private readonly decisions: Decision[] = []
  private readonly listeners = new Set<() => void>()
  private cached: LabSummary
  private version = 0
  private lastMs: number | null = null
  private lastRefreshMs: number | null = null
  private sampleCount = 0
  private interference = 0
  private phase: PhaseCode = 0
  /** False while the receiver's link is down: no measurements reach the host at all. */
  private signal = true

  constructor(options: LabOptions = {}) {
    const seed = options.seed ?? 7
    const calibrationMs = options.calibrationMs ?? CALIBRATION_MS
    // 0 means "calibrate instantly" and uses the default amount of empty-room data.
    this.calibrationSamples = Math.max(
      1,
      Math.round((calibrationMs > 0 ? calibrationMs : CALIBRATION_MS) / STEP_MS),
    )
    LANE_IDS.forEach((id, index) => this.links.set(id, new Link(id, seed + index * 7919)))
    this.setLanes(["zone"])
    this.cached = this.buildSummary()
    if (calibrationMs <= 0) this.calibrateInstantly()
  }

  // ------------------------------------------------------------------------ control

  /** Choose which lanes are simulated and shown: "zone" (build B) or "track-1".."track-N" (A). */
  setLanes(ids: readonly string[]): void {
    const active = new Set(ids)
    const count = Math.max(ids.length, 1)
    let index = 0
    for (const link of this.links.values()) {
      link.active = active.has(link.id)
      link.locked = false
      if (!link.active) continue
      link.person.x = link.id === "zone" ? SCENE.widthM / 2 : ((index + 0.5) * SCENE.widthM) / count
      index += 1
    }
    this.refresh()
  }

  /** Everybody back to the start line, standing still (a new round). */
  begin(): void {
    for (const link of this.links.values()) {
      link.person.y = 0
      link.person.dir = 1
      link.person.moving = false
      link.locked = false
    }
    this.decisions.length = 0
    this.refresh()
  }

  setMoving(laneId: string, moving: boolean): void {
    const link = this.links.get(laneId)
    if (link && !link.locked) link.person.moving = moving
  }

  /**
   * Freeze a person for the rest of the round (eliminated, or already at the finish): they stand
   * still and no longer react to the controls. `begin()` (a new round) releases everybody.
   */
  lock(laneId: string): void {
    const link = this.links.get(laneId)
    if (!link) return
    link.locked = true
    link.person.moving = false
  }

  /** Free everybody (the round was reset). */
  release(): void {
    for (const link of this.links.values()) link.locked = false
  }

  isLocked(laneId: string): boolean {
    return this.links.get(laneId)?.locked ?? false
  }

  setInterference(level: number): void {
    this.interference = Math.min(Math.max(Math.round(level), 0), INTERFERENCE_FACTORS.length - 1)
    this.refresh()
  }

  setPhase(phase: PhaseCode): void {
    this.phase = phase
  }

  /**
   * The receiver (the CSI receiver is the traffic-light tower itself) lost or regained its link to
   * the host. While it is lost there are no measurements: the views show an empty channel, the
   * decision is UNKNOWN and no decision reaches the game. The people in the room still move.
   */
  setSignal(on: boolean): void {
    if (on === this.signal) return
    this.signal = on
    if (!on) {
      for (const link of this.links.values()) {
        if (!link.calibrated) continue
        link.lastState = "unknown"
        link.lastScore = 0
      }
    }
    this.refresh()
  }

  get hasSignal(): boolean {
    return this.signal
  }

  // --------------------------------------------------------------------------- query

  get ready(): boolean {
    return [...this.links.values()].every((link) => link.calibrated)
  }

  get interferenceLevel(): number {
    return this.interference
  }

  view(laneId: string): LinkView | undefined {
    return this.links.get(laneId)
  }

  summary(): LabSummary {
    return this.cached
  }

  subscribe(listener: () => void): () => void {
    this.listeners.add(listener)
    return () => this.listeners.delete(listener)
  }

  /** Decisions made since the last call (oldest first); the observation source consumes them. */
  drainDecisions(): Decision[] {
    return this.decisions.splice(0, this.decisions.length)
  }

  // ------------------------------------------------------------------------ simulate

  advance(nowMs: number): void {
    if (this.lastMs === null) {
      this.lastMs = nowMs
      return
    }
    // Calibrating an empty room has nothing to replay (no person, no game), so a stall of the page
    // (the first 3D frames, a busy device) must not stretch it: it may catch up its whole length.
    const longest = this.ready ? MAX_CATCH_UP_MS : Math.max(MAX_CATCH_UP_MS, CALIBRATION_MS)
    if (nowMs - this.lastMs > longest) this.lastMs = nowMs - longest
    let stepped = false
    while (this.lastMs + STEP_MS <= nowMs) {
      this.lastMs += STEP_MS
      this.step(this.lastMs)
      stepped = true
    }
    // The snapshot is what React re-renders from: ten times a second is plenty for the eye, and
    // every refresh re-renders every card and the 3D scene that subscribe to it.
    if (
      stepped &&
      (this.lastRefreshMs === null || this.lastMs - this.lastRefreshMs >= REFRESH_MS)
    ) {
      this.refresh()
      this.lastRefreshMs = this.lastMs
    }
  }

  private calibrateInstantly(): void {
    const sigma = NOISE_SIGMA
    for (let i = 0; i < this.calibrationSamples; i++) {
      for (const link of this.links.values()) {
        measureAmplitudes(link.room, [], sigma, link.rng, link.frame)
        link.calibrator.add(link.frame)
      }
    }
    for (const link of this.links.values()) this.finishCalibration(link)
    this.refresh()
  }

  private finishCalibration(link: Link): void {
    const { mean, noiseVariance } = link.calibrator.finish()
    link.baselineMean = mean
    link.noiseVariance = noiseVariance
    link.detector.setNoiseVariance(noiseVariance)
    link.calibrated = true
  }

  private step(timeMs: number): void {
    for (const link of this.links.values()) {
      if (link.calibrated && !link.active) continue
      this.stepLink(link, timeMs)
    }
    this.sampleCount += 1
  }

  private stepLink(link: Link, timeMs: number): void {
    const person = link.person
    const reflectors: Reflector[] = []
    if (link.calibrated) {
      if (person.moving) {
        person.y += person.dir * WALK_SPEED_MS * (STEP_MS / 1000)
        if (person.y >= SCENE.lengthM) {
          person.y = SCENE.lengthM
          person.dir = -1
        } else if (person.y <= 0) {
          person.y = 0
          person.dir = 1
        }
      }
      const breath =
        BREATH_AMPLITUDE_M * Math.sin(2 * Math.PI * BREATH_HZ * (timeMs / 1000) + link.breathPhase)
      reflectors.push({ length: pathLength(person) + breath, amplitude: PERSON_AMPLITUDE })
    }
    if (!this.signal) {
      // nothing is measured (and an unfinished calibration waits for the link to return)
      this.writeColumn(link, null, link.calibrated ? STATE_UNKNOWN : STATE_CALIBRATING)
      return
    }
    const sigma = NOISE_SIGMA * (link.calibrated ? INTERFERENCE_FACTORS[this.interference] : 1)
    measureAmplitudes(link.room, reflectors, sigma, link.rng, link.frame)

    if (!link.calibrated) {
      link.calibrator.add(link.frame)
      this.writeColumn(link, null, STATE_CALIBRATING)
      if (link.calibrator.count >= this.calibrationSamples) this.finishCalibration(link)
      return
    }

    link.detector.push(link.frame)
    link.samples += 1
    this.writeColumn(link, link.frame, STATE_CODE[link.lastState])
    if (link.active && link.samples % DECISION_EVERY === 0 && link.detector.ready) {
      const score = link.detector.score()
      const state = classify(score)
      link.lastScore = score
      link.lastState = state
      link.scoreHist[(link.head + COLS - 1) % COLS] = score
      link.stateHist[(link.head + COLS - 1) % COLS] = STATE_CODE[state]
      this.decisions.push({
        laneId: link.id,
        state,
        score,
        x: person.x,
        y: person.y,
        atMs: timeMs,
      })
      if (this.decisions.length > 400) this.decisions.splice(0, this.decisions.length - 400)
    }
  }

  /**
   * Append one history column: how far each subcarrier's amplitude is from its own recent
   * average, in units of 8 noise standard deviations (so plain noise stays dim and a walking
   * person saturates). A person standing still adds a constant reflection, which the average
   * absorbs, so only CHANGE lights up: stripes while moving, a dark picture while still.
   */
  private writeColumn(link: Link, frame: Float32Array | null, state: number): void {
    const column = link.head
    const base = column * N_SUB
    if (frame === null) {
      link.heat.fill(0, base, base + N_SUB)
    } else {
      const scale = 8 * Math.sqrt(link.noiseVariance)
      for (let k = 0; k < N_SUB; k++) {
        if (!link.emaReady) link.ema[k] = frame[k]
        const deviation = (frame[k] - link.ema[k]) / scale
        link.heat[base + k] = Math.max(-1, Math.min(1, deviation))
        link.ema[k] += EMA_ALPHA * (frame[k] - link.ema[k])
      }
      link.emaReady = true
    }
    link.scoreHist[column] = link.lastScore
    link.stateHist[column] = state
    link.phaseHist[column] = this.phase
    link.head = (column + 1) % COLS
    link.written = Math.min(link.written + 1, COLS)
  }

  private refresh(): void {
    this.cached = this.buildSummary()
    for (const listener of [...this.listeners]) listener()
  }

  private buildSummary(): LabSummary {
    const all = [...this.links.values()]
    const calibrated = all.every((link) => link.calibrated)
    const progress = calibrated
      ? 1
      : Math.min(...all.map((link) => link.calibrator.count / this.calibrationSamples))
    this.version += 1
    return {
      version: this.version,
      calibrated,
      calibrationProgress: Math.min(progress, 1),
      noiseVariance: all[0]?.noiseVariance ?? 0,
      interference: this.interference,
      links: all
        .filter((link) => link.active)
        .map((link) => ({
          id: link.id,
          state: link.calibrated ? link.lastState : "calibrating",
          score: link.lastScore,
          x: link.person.x,
          y: link.person.y,
          moving: link.person.moving,
        })),
    }
  }
}
