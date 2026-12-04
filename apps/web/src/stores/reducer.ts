import type {
  DeviceStatus,
  GamePhase,
  GameSnapshot,
  MotionObservation,
  MotionState,
  ObservationQuality,
  RoundEndReason,
  ServerEvent,
  SoundCue,
  SourceStatus,
} from "@/types/contracts"

/** One sampled observation (diagnostics are sampled by the server, ~5 Hz). */
export interface Sample {
  t: number
  motion: MotionState
  quality: ObservationQuality
  /** null for zone-scope observations. */
  trackId: string | null
}

/** A phase on the session timeline. `endMs` is null while the phase has no known end. */
export interface PhaseSpan {
  phase: GamePhase
  startMs: number
  endMs: number | null
}

export interface History {
  samples: Sample[]
  spans: PhaseSpan[]
  violations: { t: number; playerId: string | null }[]
}

export const emptyHistory: History = { samples: [], spans: [], violations: [] }
const SAMPLE_LIMIT = 600

/**
 * Track the phase timeline from snapshots. A phase starts exactly when the previous bounded one
 * ended (deadline chaining), which keeps the boundaries exact without a per-phase event.
 */
export function updateSpans(spans: PhaseSpan[], game: GameSnapshot): PhaseSpan[] {
  if (game.phase === "idle") return []
  const last = spans.at(-1)
  const finishedAt = game.result?.finishedAtSessionMs ?? null
  const plannedEnd = game.phase === "finished" ? null : game.phaseEndsAtSessionMs

  if (last?.phase === game.phase) {
    return [...spans.slice(0, -1), { ...last, endMs: plannedEnd }]
  }
  if (!last) {
    // First snapshot of a round (or joining mid-round: the start is then approximate).
    const startMs = game.phase === "countdown" ? 0 : (game.sessionTimeMs ?? 0)
    return [{ phase: game.phase, startMs, endMs: plannedEnd }]
  }
  // The next phase starts where the previous bounded one ended; a cut-short round ends it earlier.
  const previousEnd = last.endMs ?? game.sessionTimeMs ?? 0
  const startMs = finishedAt === null ? previousEnd : Math.min(previousEnd, finishedAt)
  return [
    ...spans.slice(0, -1),
    { ...last, endMs: startMs },
    { phase: game.phase, startMs, endMs: plannedEnd },
  ]
}

/**
 * Event-log entries carry structured data, never finished sentences: the text is built at
 * render time in the current language.
 */
export type LogEntry = {
  /** Unique within a connection: the event sequence. */
  id: number
  sessionTimeMs: number | null
} & (
  | { kind: "roundStarted" }
  | { kind: "violation"; playerId: string | null }
  | { kind: "finished"; reason: RoundEndReason; winnerId: string | null }
  | { kind: "error"; code: string; message: string }
)

/** A server-reported problem shown in the banner; the code selects the translated text. */
export interface ErrorInfo {
  code: string
  message: string
}

/** The part of the client state that follows the event stream. */
export interface StreamState {
  game: GameSnapshot | null
  source: SourceStatus | null
  /** Last applied sequence; -1 until the first snapshot. */
  lastSequence: number
  /** performance.now() when `game` was last replaced (for local clock extrapolation). */
  gameReceivedAtMs: number
  lastObservation: MotionObservation | null
  history: History
  /** Virtual/physical controller state from device.updated (null until known). */
  device: DeviceStatus | null
  /** performance.now() when `device` was last replaced (for the local timer). */
  deviceReceivedAtMs: number
  /** Latest non-silent sound cue; `sequence` makes repeated cues distinguishable. */
  lastCue: { cue: Exclude<SoundCue, "none">; sequence: number; atMs: number } | null
  health: "ok" | "degraded" | "error"
  error: ErrorInfo | null
  log: LogEntry[]
}

export const initialStreamState: StreamState = {
  game: null,
  source: null,
  lastSequence: -1,
  gameReceivedAtMs: 0,
  lastObservation: null,
  history: emptyHistory,
  device: null,
  deviceReceivedAtMs: 0,
  lastCue: null,
  health: "ok",
  error: null,
  log: [],
}

const LOG_LIMIT = 50

export interface ReduceResult {
  state: StreamState
  /** True when a gap was detected: the caller must reconnect to get a fresh snapshot. */
  resync: boolean
}

function withLog(state: StreamState, entry: LogEntry): StreamState {
  return { ...state, log: [entry, ...state.log].slice(0, LOG_LIMIT) }
}

/**
 * Apply one server event (websocket.md): a snapshot replaces the state, duplicates are ignored,
 * later events apply strictly in order, and a gap requests a resync instead of guessing.
 */
export function reduceEvent(state: StreamState, event: ServerEvent, nowMs: number): ReduceResult {
  if (event.type === "system.snapshot") {
    return {
      resync: false,
      state: {
        ...state,
        game: event.data.game,
        source: event.data.source,
        lastSequence: event.sequence,
        gameReceivedAtMs: nowMs,
        lastObservation: null,
        history: {
          ...emptyHistory,
          spans: updateSpans([], event.data.game),
        },
        error: null,
      },
    }
  }

  if (event.type === "system.heartbeat") {
    // Heartbeats do not advance the sequence; a larger latestSequence means we missed events.
    if (state.lastSequence >= 0 && event.data.latestSequence > state.lastSequence) {
      return { state, resync: true }
    }
    return { state: { ...state, health: event.data.health }, resync: false }
  }

  if (state.lastSequence < 0) return { state, resync: false } // wait for the snapshot
  if (event.sequence <= state.lastSequence) return { state, resync: false } // duplicate
  if (event.sequence > state.lastSequence + 1) return { state, resync: true } // gap

  const next: StreamState = { ...state, lastSequence: event.sequence }
  const at = event.sessionTimeMs

  switch (event.type) {
    case "game.state":
      return {
        resync: false,
        state: {
          ...next,
          game: event.data,
          gameReceivedAtMs: nowMs,
          history: { ...next.history, spans: updateSpans(next.history.spans, event.data) },
        },
      }
    case "game.started":
      return {
        resync: false,
        state: withLog(
          { ...next, error: null, history: emptyHistory, log: [] },
          { id: event.sequence, kind: "roundStarted", sessionTimeMs: at },
        ),
      }
    case "player.updated": {
      if (!next.game) return { resync: false, state: next }
      const player = event.data
      const known = next.game.players.some((p) => p.id === player.id)
      const players = known
        ? next.game.players.map((p) => (p.id === player.id ? player : p))
        : [...next.game.players, player]
      return { resync: false, state: { ...next, game: { ...next.game, players } } }
    }
    case "game.violation":
      return {
        resync: false,
        state: withLog(
          {
            ...next,
            history: {
              ...next.history,
              violations: [
                ...next.history.violations,
                { t: at ?? 0, playerId: event.data.playerId },
              ],
            },
          },
          {
            id: event.sequence,
            kind: "violation",
            playerId: event.data.playerId,
            sessionTimeMs: at,
          },
        ),
      }
    case "game.finished":
      return {
        resync: false,
        state: withLog(next, {
          id: event.sequence,
          kind: "finished",
          reason: event.data.reason,
          winnerId: event.data.winnerId,
          sessionTimeMs: at,
        }),
      }
    case "detection.result":
      return {
        resync: false,
        state: {
          ...next,
          lastObservation: event.data,
          history: {
            ...next.history,
            samples: [
              ...next.history.samples,
              {
                t: event.data.sessionTimeMs,
                motion: event.data.motion,
                quality: event.data.quality,
                trackId: event.data.trackId,
              },
            ].slice(-SAMPLE_LIMIT),
          },
        },
      }
    case "source.updated":
      return { resync: false, state: { ...next, source: event.data } }
    case "device.updated": {
      const cue = event.data.display?.soundCue ?? "none"
      return {
        resync: false,
        state: {
          ...next,
          device: event.data,
          deviceReceivedAtMs: nowMs,
          lastCue: cue === "none" ? next.lastCue : { cue, sequence: event.sequence, atMs: nowMs },
        },
      }
    }
    case "system.error":
      return {
        resync: false,
        state: withLog(
          { ...next, error: { code: event.data.code, message: event.data.message } },
          {
            id: event.sequence,
            kind: "error",
            code: event.data.code,
            message: event.data.message,
            sessionTimeMs: at,
          },
        ),
      }
    default:
      return { resync: false, state: next } // tracking.frame, device.updated: not used yet
  }
}

/**
 * Apply a REST reply only if it is at least as recent as what the stream already delivered,
 * so a slow response can never roll the UI back.
 */
export function reduceRestSnapshot(
  state: StreamState,
  snapshot: GameSnapshot,
  nowMs: number,
): StreamState {
  if (state.game && snapshot.lastEventSequence < state.lastSequence) return state
  if (
    state.game &&
    snapshot.lastEventSequence === state.lastSequence &&
    snapshot.revision < state.game.revision
  ) {
    return state
  }
  return {
    ...state,
    game: snapshot,
    gameReceivedAtMs: nowMs,
    lastSequence: Math.max(state.lastSequence, snapshot.lastEventSequence),
  }
}
