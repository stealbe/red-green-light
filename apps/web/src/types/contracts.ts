// Wire contracts (camelCase JSON). Python (rlgl_core.contracts) is the canonical source;
// these types mirror docs/schemas/*.schema.json.

export type GamePhase = "idle" | "countdown" | "green" | "red_grace" | "red" | "finished"
export type GameMode = "A" | "B"
export type SourceMode = "mock" | "simulation" | "replay" | "physical"
export type MotionState = "move" | "still" | "unknown"
export type PlayerStatus = "active" | "eliminated" | "finished"
export type ObservationQuality = "valid" | "uncertain" | "unavailable"
export type SourceState = "unconfigured" | "loading" | "calibrating" | "ready" | "error"
export type RoundEndReason =
  "winner" | "violation" | "all_eliminated" | "timeout" | "stopped" | "source_unavailable"

export interface Position2D {
  x: number
  y: number
}

export interface PlayerState {
  id: string
  trackId: string | null
  status: PlayerStatus
  motion: MotionState
  quality: ObservationQuality
  position: Position2D | null
  zoneId: string | null
}

export interface RoundResult {
  reason: RoundEndReason
  winnerId: string | null
  finishedAtSessionMs: number
}

export interface GameSnapshot {
  schemaVersion: 1
  sessionId: string | null
  revision: number
  phase: GamePhase
  gameMode: GameMode
  sourceMode: SourceMode
  sessionTimeMs: number | null
  phaseEndsAtSessionMs: number | null
  roundEndsAtSessionMs: number | null
  players: PlayerState[]
  zoneMotion: MotionState
  result: RoundResult | null
  lastEventSequence: number
}

export interface GameConfig {
  gameMode: GameMode
  playerCount: number
  sourceMode: SourceMode
  countdownMs: number
  greenMinMs: number
  greenMaxMs: number
  redMinMs: number
  redMaxMs: number
  redGraceMs: number
  roundTimeoutMs: number
  observationMaxAgeMs: number
  unknownAbortMs: number
  finishZoneId: string
  seed: number | null
}

export interface SourceCapabilities {
  rawCsi: boolean
  zoneMotion: boolean
  personMotion: boolean
  tracking: boolean
  position: boolean
}

export interface SourceStatus {
  mode: SourceMode
  sourceId: string | null
  state: SourceState
  capabilities: SourceCapabilities
  message: string | null
}

export type LightState = "off" | "green" | "red"
export type SoundCue = "none" | "green" | "red" | "violation" | "finish"

export interface DeviceDisplay {
  light: LightState
  phase: GamePhase
  remainingMs: number | null
  soundCue: SoundCue
  message: string | null
  winnerId: string | null
}

export interface DeviceStatus {
  connected: boolean
  display: DeviceDisplay | null
  errorCode: string | null
}

export interface DatasetInfo {
  datasetId: string
  description: string
  gameMode: GameMode
  durationMs: number
  kind: string
  recommendedConfig: Record<string, unknown>
}

export interface MotionObservation {
  observationId: string
  sessionId: string
  sourceId: string
  sequence: number
  sessionTimeMs: number
  scope: "zone" | "person"
  trackId: string | null
  motion: MotionState
  confidence: number | null
  quality: ObservationQuality
  zoneId: string | null
}

interface Envelope<T extends string, D> {
  schemaVersion: 1
  type: T
  sequence: number
  sessionId: string | null
  timestampMs: number
  sessionTimeMs: number | null
  data: D
}

export type ServerEvent =
  | Envelope<"system.snapshot", { game: GameSnapshot; source: SourceStatus }>
  | Envelope<"game.state", GameSnapshot>
  | Envelope<"game.started", { sessionId: string; config: GameConfig }>
  | Envelope<"game.finished", RoundResult>
  | Envelope<"game.violation", { playerId: string | null; phase: "red"; observationId: string }>
  | Envelope<"player.updated", PlayerState>
  | Envelope<"detection.result", MotionObservation>
  | Envelope<"source.updated", SourceStatus>
  | Envelope<"system.error", { code: string; message: string; recoverable: boolean }>
  | Envelope<
      "system.heartbeat",
      { serverTimeMs: number; latestSequence: number; health: "ok" | "degraded" | "error" }
    >
  | Envelope<"device.updated", DeviceStatus>
  // Known on the wire but not used by the dashboard yet.
  | Envelope<"tracking.frame", unknown>

export interface ApiErrorBody {
  error: { code: string; message: string; details: unknown }
}
