import type { EngineObservation } from "@/engine"
import type {
  DatasetInfo,
  GameMode,
  MotionState,
  ObservationQuality,
  Position2D,
  SourceCapabilities,
} from "@/types/contracts"

// ---------------------------------------------------------------- bundled replay scenarios

interface Manifest {
  scenarioId: string
  description?: string
  gameMode: GameMode
  durationMs: number
  observationFile?: string
  trackIds?: string[]
  provenance: { kind: "scripted" | "recorded"; note?: string }
  recommendedConfig?: Record<string, unknown>
}

export interface ReplayRecord {
  tMs: number
  scope: "zone" | "person"
  trackId?: string | null
  motion: MotionState
  quality: ObservationQuality
  position?: Position2D | null
  zoneId?: string | null
}

export interface Scenario {
  manifest: Manifest
  records: ReplayRecord[]
}

const manifestFiles = import.meta.glob<Manifest>(
  "../../../../simulation/scenarios/*/scenario.json",
  {
    eager: true,
    import: "default",
  },
)
const recordFiles = import.meta.glob<string>("../../../../simulation/scenarios/*/*.jsonl", {
  eager: true,
  query: "?raw",
  import: "default",
})

export function parseRecords(text: string): ReplayRecord[] {
  return text
    .split("\n")
    .filter((line) => line.trim() !== "")
    .map((line, index) => {
      const record = JSON.parse(line) as ReplayRecord
      if (typeof record.tMs !== "number" || !record.motion || !record.quality || !record.scope) {
        throw new Error(`Invalid replay record on line ${index + 1}`)
      }
      return record
    })
}

/** The scenarios shipped in simulation/scenarios, available without any server. */
export function bundledScenarios(): Scenario[] {
  return Object.entries(manifestFiles)
    .map(([path, manifest]) => {
      const folder = path.slice(0, path.lastIndexOf("/"))
      const file = `${folder}/${manifest.observationFile ?? "observations.jsonl"}`
      const text = recordFiles[file]
      if (text === undefined) throw new Error(`Missing observations for ${manifest.scenarioId}`)
      return { manifest, records: parseRecords(text) }
    })
    .sort((a, b) => a.manifest.scenarioId.localeCompare(b.manifest.scenarioId))
}

export function datasetInfo(scenario: Scenario): DatasetInfo {
  const { manifest } = scenario
  return {
    datasetId: manifest.scenarioId,
    description: manifest.description ?? "",
    gameMode: manifest.gameMode,
    durationMs: manifest.durationMs,
    kind: manifest.provenance.kind,
    recommendedConfig: manifest.recommendedConfig ?? {},
  }
}

// -------------------------------------------------------------------------- source contract

export interface RoundProfile {
  gameMode: GameMode
  playerCount: number
  finishZoneId: string
}

export interface PollResult {
  observations: Omit<EngineObservation, "sessionId" | "observationId">[]
  /** True once a finite source (replay) has delivered its last observation. */
  ended: boolean
}

/** A browser-side observation source: the same roles as the backend's mock/replay providers. */
export interface DemoSource {
  mode: "mock" | "replay"
  sourceId: string
  describe(): string
  capabilities(): SourceCapabilities
  /** Declared track -> participant mapping, or null when identity cannot be verified. */
  trackIds(count: number): string[] | null
  begin(profile: RoundProfile): void
  poll(sessionTimeMs: number): PollResult
}

const NO_CAPABILITIES: SourceCapabilities = {
  rawCsi: false,
  zoneMotion: false,
  personMotion: false,
  tracking: false,
  position: false,
}

// ------------------------------------------------------------------------------- mock source

export const MOCK_SCENARIOS = ["interactive", "still", "move", "unknown", "finish"] as const
export type MockScenario = (typeof MOCK_SCENARIOS)[number]

const SCRIPTED: Record<string, [MotionState, ObservationQuality]> = {
  still: ["still", "valid"],
  move: ["move", "valid"],
  unknown: ["unknown", "unavailable"],
  finish: ["still", "valid"],
}
const FINISH_AFTER_MS = 8000
const MOCK_INTERVAL_MS = 100

export interface LaneState {
  moving: boolean
  atFinish: boolean
}

/** Lanes the visitor can drive in the "interactive" scenario: "zone" (B) or "track-N" (A). */
export type Lanes = Map<string, LaneState>

export class MockSource implements DemoSource {
  readonly mode = "mock" as const
  readonly sourceId = "mock-1"
  readonly scenario: MockScenario
  readonly lanes: Lanes = new Map()
  private profile: RoundProfile = { gameMode: "B", playerCount: 1, finishZoneId: "finish" }
  private sequence = 0
  private lastEmitMs = -Infinity

  constructor(scenario: MockScenario) {
    this.scenario = scenario
  }

  describe(): string {
    return `mock scenario: ${this.scenario}`
  }

  capabilities(): SourceCapabilities {
    return { ...NO_CAPABILITIES, zoneMotion: true, personMotion: true, tracking: true }
  }

  trackIds(count: number): string[] {
    return Array.from({ length: count }, (_, i) => `track-${i + 1}`)
  }

  begin(profile: RoundProfile): void {
    this.profile = profile
    this.sequence = 0
    this.lastEmitMs = -Infinity
    this.lanes.clear()
    for (const id of this.laneIds()) this.lanes.set(id, { moving: false, atFinish: false })
  }

  laneIds(): string[] {
    return this.profile.gameMode === "B" ? ["zone"] : this.trackIds(this.profile.playerCount)
  }

  poll(sessionTimeMs: number): PollResult {
    const now = Math.max(0, sessionTimeMs)
    if (now - this.lastEmitMs < MOCK_INTERVAL_MS) return { observations: [], ended: false }
    this.lastEmitMs = now
    const observations: PollResult["observations"] = []
    for (const [index, lane] of this.laneIds().entries()) {
      const state = this.lanes.get(lane) ?? { moving: false, atFinish: false }
      const [motion, quality] = this.motionFor(state, index, now)
      const zone = this.zoneFor(state, index, now)
      this.sequence += 1
      observations.push({
        sequence: this.sequence,
        sessionTimeMs: now,
        scope: lane === "zone" ? "zone" : "person",
        trackId: lane === "zone" ? null : lane,
        motion,
        quality,
        zoneId: lane === "zone" ? null : zone,
        position: null,
      })
    }
    return { observations, ended: false }
  }

  private motionFor(
    state: LaneState,
    index: number,
    now: number,
  ): [MotionState, ObservationQuality] {
    if (this.scenario === "interactive") return [state.moving ? "move" : "still", "valid"]
    void index
    void now
    return SCRIPTED[this.scenario]
  }

  private zoneFor(state: LaneState, index: number, now: number): string {
    const finish = this.profile.finishZoneId
    if (this.scenario === "interactive") return state.atFinish ? finish : "playfield"
    return this.scenario === "finish" && index === 0 && now >= FINISH_AFTER_MS
      ? finish
      : "playfield"
  }
}

// ----------------------------------------------------------------------------- replay source

export class ReplaySource implements DemoSource {
  readonly mode = "replay" as const
  readonly sourceId = "replay-1"
  private readonly scenario: Scenario
  private next = 0

  constructor(scenario: Scenario) {
    this.scenario = scenario
  }

  describe(): string {
    const { scenarioId, provenance } = this.scenario.manifest
    return `observation replay '${scenarioId}' (${provenance.kind}); normalized observations, not CSI`
  }

  capabilities(): SourceCapabilities {
    const records = this.scenario.records
    const person = records.some((r) => r.scope === "person")
    return {
      ...NO_CAPABILITIES,
      zoneMotion: records.some((r) => r.scope === "zone"),
      personMotion: person,
      tracking: person,
      position: records.some((r) => r.position != null),
    }
  }

  trackIds(count: number): string[] | null {
    const declared = this.scenario.manifest.trackIds ?? []
    return declared.length >= count ? declared.slice(0, count) : null
  }

  begin(): void {
    this.next = 0
  }

  poll(sessionTimeMs: number): PollResult {
    const { records } = this.scenario
    const observations: PollResult["observations"] = []
    while (this.next < records.length && records[this.next].tMs <= sessionTimeMs) {
      const record = records[this.next]
      this.next += 1
      observations.push({
        sequence: this.next,
        sessionTimeMs: record.tMs,
        scope: record.scope,
        trackId: record.trackId ?? null,
        motion: record.motion,
        quality: record.quality,
        zoneId: record.zoneId ?? null,
        position: record.position ?? null,
      })
    }
    return { observations, ended: this.next >= records.length }
  }
}
