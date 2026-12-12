import { useSyncExternalStore } from "react"

/**
 * How much the 3D scene may cost. The scene is the heaviest thing on the page (continuous WebGL
 * rendering), so it adapts to the device:
 *   full  nicest picture, still frame-capped and paused while it is off screen or the tab is hidden
 *   lite  economy: no antialiasing, no extra light, no 3D wave shell, lower resolution and frame rate
 *   off   no 3D at all (no WebGL context, no memory); the simulation and the controls keep working
 */
export type Quality = "full" | "lite" | "off"

export const QUALITIES: readonly Quality[] = ["full", "lite", "off"]

export interface QualityProfile {
  /** Upper bound of rendered frames per second. */
  fps: number
  dpr: number | [number, number]
  antialias: boolean
  /** The warm point light and the 3D wave shell. */
  richLighting: boolean
  pulsesPerPath: number
}

export const PROFILES: Record<Exclude<Quality, "off">, QualityProfile> = {
  full: { fps: 40, dpr: [1, 1.5], antialias: true, richLighting: true, pulsesPerPath: 2 },
  lite: { fps: 24, dpr: 1, antialias: false, richLighting: false, pulsesPerPath: 1 },
}

/** What the browser tells us about the device (all optional: not every browser exposes them). */
export interface DeviceHints {
  cores?: number
  memoryGb?: number
  saveData?: boolean
  reducedMotion?: boolean
  coarsePointer?: boolean
}

/**
 * A weak device starts with the scene off (turned on by the visitor, with a warning); a modest one
 * starts in economy mode; the rest get the full picture. These are heuristics, the frame-rate
 * watchdog corrects them.
 */
export function defaultQuality(hints: DeviceHints): Quality {
  const { cores, memoryGb, saveData, reducedMotion, coarsePointer } = hints
  if (saveData || reducedMotion) return "off"
  if ((cores !== undefined && cores <= 2) || (memoryGb !== undefined && memoryGb <= 2)) return "off"
  if (coarsePointer) return "lite"
  if ((cores !== undefined && cores <= 4) || (memoryGb !== undefined && memoryGb <= 4))
    return "lite"
  return "full"
}

/** The next step down when the device cannot keep up; `null` when nothing is left to give up. */
export function downgrade(quality: Quality): Quality | null {
  return quality === "full" ? "lite" : quality === "lite" ? "off" : null
}

function isQuality(value: unknown): value is Quality {
  return value === "full" || value === "lite" || value === "off"
}

export function readHints(): DeviceHints {
  if (typeof navigator === "undefined") return {}
  const nav = navigator as Navigator & {
    deviceMemory?: number
    connection?: { saveData?: boolean }
  }
  const media = (query: string) =>
    typeof window.matchMedia === "function" && window.matchMedia(query).matches
  return {
    cores: nav.hardwareConcurrency,
    memoryGb: nav.deviceMemory,
    saveData: nav.connection?.saveData === true,
    reducedMotion: media("(prefers-reduced-motion: reduce)"),
    coarsePointer: media("(pointer: coarse)"),
  }
}

const STORAGE_KEY = "rlgl.quality"

/** Order of precedence: ?quality= in the URL (tests, sharing), the visitor's saved choice, the guess. */
function initialQuality(): Quality {
  try {
    const fromUrl = new URLSearchParams(window.location.search).get("quality")
    if (isQuality(fromUrl)) return fromUrl
    const saved = window.localStorage.getItem(STORAGE_KEY)
    if (isQuality(saved)) return saved
  } catch {
    // storage or URL not available: fall through to the guess
  }
  return defaultQuality(readHints())
}

type Notice = "lite" | "off" | null

interface State {
  quality: Quality
  /** Set when the watchdog (not the visitor) lowered the quality: explained once, then cleared. */
  notice: Notice
}

let state: State | null = null
const listeners = new Set<() => void>()

function current(): State {
  if (state === null) state = { quality: initialQuality(), notice: null }
  return state
}

function publish(next: State): void {
  state = next
  for (const listener of [...listeners]) listener()
}

/** The visitor's choice: remembered, and any automatic notice is dismissed. */
export function setQuality(quality: Quality): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, quality)
  } catch {
    // private mode: the choice just lasts for this page view
  }
  publish({ quality, notice: null })
}

/** The watchdog lowered the quality: not remembered (the next visit tries again), but explained. */
export function degradeAutomatically(): void {
  const next = downgrade(current().quality)
  if (next === null || next === "full") return
  publish({ quality: next, notice: next })
}

export function dismissQualityNotice(): void {
  publish({ ...current(), notice: null })
}

/** For tests. */
export function resetQualityForTests(): void {
  state = null
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function useQuality(): State {
  return useSyncExternalStore(subscribe, current, current)
}

/**
 * Frame-rate watchdog: feed it the time between rendered frames; after a full window it says
 * whether the device is too slow for the current quality. Long gaps (a paused scene) are ignored.
 */
export class FrameWatch {
  private total = 0
  private count = 0
  private readonly slowMs: number
  private readonly window: number

  /** `slowMs`: mean frame time (ms) above which the device is considered too slow. */
  constructor(slowMs: number, window = 90) {
    this.slowMs = slowMs
    this.window = window
  }

  /** Returns true once, when a whole window of frames was too slow. */
  push(deltaMs: number): boolean {
    if (deltaMs > 400) return false // the tab was hidden or the scene paused, not slowness
    this.total += deltaMs
    this.count += 1
    if (this.count < this.window) return false
    const mean = this.total / this.count
    this.total = 0
    this.count = 0
    return mean > this.slowMs
  }
}

/**
 * Turns the frame driver's ticks into frame times the watchdog may judge. A scene that is drawn only
 * while something changes has pauses between its frames (the scroll stopped for a moment, the
 * camera arrived): those are not slowness. Only the time between two frames drawn one right after
 * the other counts. The first frames are left out too: they compile shaders and upload textures.
 */
export class FrameGaps {
  private lastDraw: number | null = null
  private drawn = 0
  private readonly warmUp: number

  constructor(warmUp = 20) {
    this.warmUp = warmUp
  }

  /** A tick that draws nothing (the scene is still, hidden or off screen) breaks the run. */
  pause(): void {
    this.lastDraw = null
  }

  /** A frame is drawn at `time` (ms): the time since the previous one, if it may be judged. */
  draw(time: number): number | null {
    const gap = this.lastDraw === null ? null : time - this.lastDraw
    this.lastDraw = time
    this.drawn += 1
    return this.drawn > this.warmUp ? gap : null
  }
}

/** Mean frame time that counts as "too slow": a clear margin below what the cap would deliver. */
export const SLOW_MS: Record<Exclude<Quality, "off">, number> = {
  full: 55, // below ~18 fps while the cap is 40
  lite: 90, // below ~11 fps while the cap is 24
}
