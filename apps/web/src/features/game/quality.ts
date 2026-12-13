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

/** Order of precedence: ?<param>= in the URL (tests, sharing), the visitor's saved choice, the default. */
function initialQuality(key: string, param: string, fallback: () => Quality): Quality {
  try {
    const fromUrl = new URLSearchParams(window.location.search).get(param)
    if (isQuality(fromUrl)) return fromUrl
    const saved = window.localStorage.getItem(key)
    if (isQuality(saved)) return saved
  } catch {
    // storage or URL not available: fall through to the default
  }
  return fallback()
}

type Notice = "lite" | "off" | null

interface State {
  quality: Quality
  /** Set when the watchdog (not the visitor) lowered the quality: explained once, then cleared. */
  notice: Notice
}

/**
 * The quality of one 3D scene: what the visitor chose (remembered), or a default; lowered by the
 * frame-rate watchdog when the device cannot keep up. The page has two such scenes with their own
 * switches: the product story and the game field (the simulator).
 */
export class QualityStore {
  private state: State | null = null
  private readonly listeners = new Set<() => void>()
  private readonly key: string
  private readonly param: string
  private fallback: () => Quality

  constructor(key: string, param: string, fallback: () => Quality) {
    this.key = key
    this.param = param
    this.fallback = fallback
  }

  /** The default for a visitor who has not chosen (call before the scene first renders). */
  setDefault(fallback: () => Quality): void {
    this.fallback = fallback
    this.state = null
  }

  current = (): State => {
    this.state ??= { quality: initialQuality(this.key, this.param, this.fallback), notice: null }
    return this.state
  }

  private publish(next: State): void {
    this.state = next
    for (const listener of [...this.listeners]) listener()
  }

  /** The visitor's choice: remembered, and any automatic notice is dismissed. */
  set = (quality: Quality): void => {
    try {
      window.localStorage.setItem(this.key, quality)
    } catch {
      // private mode: the choice just lasts for this page view
    }
    this.publish({ quality, notice: null })
  }

  /** The watchdog lowered the quality: not remembered (the next visit tries again), but explained. */
  degrade = (): void => {
    const next = downgrade(this.current().quality)
    if (next === null || next === "full") return
    this.publish({ quality: next, notice: next })
  }

  dismissNotice = (): void => {
    this.publish({ ...this.current(), notice: null })
  }

  /** For tests. */
  reset(): void {
    this.state = null
  }

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener)
    return () => this.listeners.delete(listener)
  }
}

const guess = () => defaultQuality(readHints())

/** The product story (the receiver and the transmitter at the top of the landing page). */
export const storyQuality = new QualityStore("rlgl.quality", "quality", guess)
/**
 * The game field (the simulator's 3D view). The landing page starts it OFF (see landing/main.tsx):
 * a visitor turns it on; the local panel keeps the device guess. `?field=` in the URL forces it.
 */
export const fieldQuality = new QualityStore("rlgl.quality.field", "field", guess)

export function useQuality(store: QualityStore = storyQuality): State {
  return useSyncExternalStore(store.subscribe, store.current, store.current)
}

// The product story's store, under the names the page has used so far.
export const setQuality = storyQuality.set
export const degradeAutomatically = storyQuality.degrade
export const dismissQualityNotice = storyQuality.dismissNotice
export function resetQualityForTests(): void {
  storyQuality.reset()
  fieldQuality.reset()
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
