import type {
  GamePhase,
  MotionState,
  ObservationQuality,
  PlayerState,
  Position2D,
  RoundEndReason,
} from "@/types/contracts"

/** Same codes as the reference engine's golden traces (simulation/golden). */
export type EngineErrorCode =
  | "INVALID_PHASE"
  | "UNSUPPORTED_OPERATION"
  | "INVALID_ROSTER"
  | "INVALID_TRANSITION"
  | "VALUE_ERROR"

export class EngineError extends Error {
  readonly code: EngineErrorCode

  constructor(code: EngineErrorCode, message: string) {
    super(message)
    this.name = "EngineError"
    this.code = code
  }
}

/** A normalized observation as the engine consumes it (camelCase, like the wire contract). */
export interface EngineObservation {
  observationId: string
  sessionId: string
  sequence: number
  sessionTimeMs: number
  scope: "zone" | "person"
  trackId: string | null
  motion: MotionState
  quality: ObservationQuality
  zoneId: string | null
  position: Position2D | null
}

export interface RoundOutcome {
  reason: RoundEndReason
  winnerId: string | null
  finishedAtMs: number
}

export type DomainEvent =
  | { type: "gameStarted"; atMs: number; sessionId: string }
  | {
      type: "phaseChanged"
      atMs: number
      phase: GamePhase
      startedAtMs: number
      endsAtMs: number | null
    }
  | { type: "playerUpdated"; atMs: number; player: PlayerState }
  | { type: "violation"; atMs: number; playerId: string | null; observationId: string }
  | ({ type: "roundFinished"; atMs: number } & RoundOutcome)
  | { type: "gameReset"; atMs: number }

/** Snapshot of the engine; identical in shape to the golden traces' `state`. */
export interface EngineState {
  sessionId: string
  sessionTimeMs: number
  phase: GamePhase
  phaseStartedAtMs: number
  phaseEndsAtMs: number | null
  roundEndsAtMs: number | null
  revision: number
  players: PlayerState[]
  result: RoundOutcome | null
}
