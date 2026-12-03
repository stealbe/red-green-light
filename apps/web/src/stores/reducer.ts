import type {
  DeviceStatus,
  GameSnapshot,
  MotionObservation,
  ServerEvent,
  SoundCue,
  SourceStatus,
} from "@/types/contracts"

export interface LogEntry {
  /** Unique within a connection: the event sequence. */
  id: number
  text: string
  sessionTimeMs: number | null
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
  /** Virtual/physical controller state from device.updated (null until known). */
  device: DeviceStatus | null
  /** performance.now() when `device` was last replaced (for the local timer). */
  deviceReceivedAtMs: number
  /** Latest non-silent sound cue; `sequence` makes repeated cues distinguishable. */
  lastCue: { cue: Exclude<SoundCue, "none">; sequence: number; atMs: number } | null
  health: "ok" | "degraded" | "error"
  error: string | null
  log: LogEntry[]
}

export const initialStreamState: StreamState = {
  game: null,
  source: null,
  lastSequence: -1,
  gameReceivedAtMs: 0,
  lastObservation: null,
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
      return { resync: false, state: { ...next, game: event.data, gameReceivedAtMs: nowMs } }
    case "game.started":
      return {
        resync: false,
        state: withLog(
          { ...next, error: null },
          { id: event.sequence, text: "Round started", sessionTimeMs: at },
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
        state: withLog(next, {
          id: event.sequence,
          text: event.data.playerId
            ? `Violation: player ${event.data.playerId} moved on RED`
            : "Violation: motion detected on RED",
          sessionTimeMs: at,
        }),
      }
    case "game.finished":
      return {
        resync: false,
        state: withLog(next, {
          id: event.sequence,
          text: `Round finished: ${event.data.reason}${event.data.winnerId ? ` (winner ${event.data.winnerId})` : ""}`,
          sessionTimeMs: at,
        }),
      }
    case "detection.result":
      return { resync: false, state: { ...next, lastObservation: event.data } }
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
          { ...next, error: event.data.message },
          { id: event.sequence, text: `Error: ${event.data.message}`, sessionTimeMs: at },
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
