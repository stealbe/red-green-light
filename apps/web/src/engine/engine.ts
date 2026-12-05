import type { GameConfig, GamePhase, PlayerState, RoundEndReason } from "@/types/contracts"
import { monotonicClock, type Clock } from "./clock"
import { createRng, randomDuration, type Rng } from "./rng"
import { rulesFor, type RuleSet } from "./rules"
import {
  EngineError,
  type DomainEvent,
  type EngineObservation,
  type EngineState,
  type RoundOutcome,
} from "./types"

/**
 * TypeScript port of the Python reference engine (core/src/rlgl_core/game/engine.py) for the
 * browser-only landing-page demo. The two implementations are kept in lock-step by golden traces
 * (simulation/golden, regenerated and checked in CI): the same inputs must give identical events
 * and state. Change rules in Python first, regenerate the traces, then update this port.
 *
 * No I/O and no timers: time comes from the injected clock. Every mutating method returns the
 * events it produced. Deadlines are half-open [start, end): at an exact boundary the next phase
 * applies. Ties at one instant resolve as: round timeout, then source loss, then phase end.
 */

const RUNNING: ReadonlySet<GamePhase> = new Set<GamePhase>([
  "countdown",
  "green",
  "red_grace",
  "red",
])

const NEXT_PHASE: Partial<Record<GamePhase, GamePhase>> = {
  countdown: "green",
  green: "red_grace",
  red_grace: "red",
  red: "green",
}

const TRANSITIONS: Record<GamePhase, readonly GamePhase[]> = {
  idle: ["countdown"],
  countdown: ["green", "finished"],
  green: ["red_grace", "finished"],
  red_grace: ["red", "finished"],
  red: ["finished", "green"],
  finished: ["idle"],
}

const STOP_REASONS: ReadonlySet<RoundEndReason> = new Set<RoundEndReason>([
  "stopped",
  "source_unavailable",
])

function samePlayer(a: PlayerState, b: PlayerState): boolean {
  return (
    a.id === b.id &&
    a.trackId === b.trackId &&
    a.status === b.status &&
    a.motion === b.motion &&
    a.quality === b.quality &&
    a.zoneId === b.zoneId &&
    (a.position === null
      ? b.position === null
      : b.position !== null && a.position.x === b.position.x && a.position.y === b.position.y)
  )
}

function newPlayer(id: string): PlayerState {
  return {
    id,
    trackId: null,
    status: "active",
    motion: "unknown",
    quality: "unavailable",
    position: null,
    zoneId: null,
  }
}

function compareObservations(a: EngineObservation, b: EngineObservation): number {
  if (a.sessionTimeMs !== b.sessionTimeMs) return a.sessionTimeMs - b.sessionTimeMs
  const trackA = a.trackId ?? ""
  const trackB = b.trackId ?? ""
  if (trackA !== trackB) return trackA < trackB ? -1 : 1
  if (a.observationId === b.observationId) return 0
  return a.observationId < b.observationId ? -1 : 1
}

export class GameEngine {
  readonly clock: Clock
  private config: GameConfig
  private rules: RuleSet
  private rng: Rng
  private outbox: DomainEvent[] = []

  private sessionId: string
  private startedAtMs: number
  private phase: GamePhase = "idle"
  private phaseStartedAtMs = 0
  private phaseEndsAtMs: number | null = null
  private roundEndsAtMs: number | null = null
  private revision = 0
  private players: PlayerState[]
  private result: RoundOutcome | null = null
  /** Session time of the last decisive observation; armed at the first GREEN. */
  private lastValidMs: number | null = null

  constructor(sessionId: string, config: GameConfig, clock: Clock = monotonicClock) {
    this.clock = clock
    this.config = config
    this.rules = rulesFor(config.gameMode)
    this.rng = createRng(config.seed)
    this.sessionId = sessionId
    this.startedAtMs = clock.nowMs()
    this.players = this.initPlayers(config)
  }

  // ------------------------------------------------------------------- queries

  get currentPhase(): GamePhase {
    return this.phase
  }

  getConfig(): GameConfig {
    return this.config
  }

  sessionTimeMs(): number {
    return this.clock.nowMs() - this.startedAtMs
  }

  getState(): EngineState {
    return {
      sessionId: this.sessionId,
      sessionTimeMs: this.sessionTimeMs(),
      phase: this.phase,
      phaseStartedAtMs: this.phaseStartedAtMs,
      phaseEndsAtMs: this.phaseEndsAtMs,
      roundEndsAtMs: this.roundEndsAtMs,
      revision: this.revision,
      players: this.players.map((p) => ({ ...p, position: p.position && { ...p.position } })),
      result: this.result && { ...this.result },
    }
  }

  // ------------------------------------------------------------------ commands

  /** Replace the configuration. Config is frozen for a round, so IDLE only. */
  configure(config: GameConfig): void {
    this.requirePhase("idle")
    this.rng = createRng(config.seed)
    this.rules = rulesFor(config.gameMode)
    this.config = config
    this.players = this.initPlayers(config)
    this.revision += 1
  }

  /** IDLE -> COUNTDOWN. FINISHED requires reset first. */
  start(roster: readonly string[] | null = null, sessionId: string | null = null): DomainEvent[] {
    this.requirePhase("idle")
    if (sessionId !== null && sessionId.trim() === "") {
      throw new EngineError("VALUE_ERROR", "sessionId must not be blank")
    }
    const players = this.initPlayers(this.config, roster)
    this.rng = createRng(this.config.seed)
    this.lastValidMs = null
    if (sessionId !== null) this.sessionId = sessionId
    this.startedAtMs = this.clock.nowMs()
    this.players = players
    this.result = null
    this.roundEndsAtMs = null
    this.revision += 1
    this.emit({ type: "gameStarted", atMs: 0, sessionId: this.sessionId })
    this.enter("countdown", 0)
    return this.drain()
  }

  /** Apply every deadline that is due at the current clock time. */
  tick(): DomainEvent[] {
    this.advance(this.sessionTimeMs())
    return this.drain()
  }

  /** Abort a running round. Idempotent in IDLE/FINISHED. */
  stop(reason: RoundEndReason = "stopped"): DomainEvent[] {
    if (!STOP_REASONS.has(reason)) {
      throw new EngineError("VALUE_ERROR", `Unsupported stop reason: ${reason}`)
    }
    const now = this.sessionTimeMs()
    this.advance(now)
    if (RUNNING.has(this.phase)) this.finish(reason, now)
    return this.drain()
  }

  /** Return to IDLE from any phase; a running round is aborted first. */
  reset(): DomainEvent[] {
    const now = this.sessionTimeMs()
    this.advance(now)
    if (RUNNING.has(this.phase)) this.finish("stopped", now)
    if (this.phase === "finished") this.transition("finished", "idle")
    this.lastValidMs = null
    this.rng = createRng(this.config.seed)
    this.phase = "idle"
    this.phaseStartedAtMs = 0
    this.phaseEndsAtMs = null
    this.startedAtMs = this.clock.nowMs()
    this.roundEndsAtMs = null
    this.result = null
    this.players = this.initPlayers(this.config)
    this.revision += 1
    this.emit({ type: "gameReset", atMs: 0 })
    return this.drain()
  }

  /** Host confirms the finish (build B only, and only during GREEN). */
  confirmFinish(): DomainEvent[] {
    if (!this.rules.supportsManualFinish) {
      throw new EngineError(
        "UNSUPPORTED_OPERATION",
        "Manual finish is not supported in this game mode",
      )
    }
    const now = this.sessionTimeMs()
    this.advance(now)
    if (this.phase !== "green") {
      throw new EngineError(
        "INVALID_PHASE",
        `Finish can only be confirmed during GREEN, current phase is ${this.phase}`,
      )
    }
    let winnerId: string | null = null
    if (this.players.length === 1) {
      winnerId = this.players[0].id
      this.replacePlayer(winnerId, now, { status: "finished" })
    }
    this.finish("winner", now, winnerId)
    return this.drain()
  }

  /** Associate a session-local track with a participant (the coordinator owns the policy). */
  bindTrack(playerId: string, trackId: string): DomainEvent[] {
    if (!RUNNING.has(this.phase)) {
      throw new EngineError("INVALID_PHASE", "Tracks can only be bound while a round is running")
    }
    if (this.players.every((p) => p.id !== playerId)) {
      throw new EngineError("INVALID_ROSTER", `Unknown player: ${playerId}`)
    }
    if (this.players.some((p) => p.trackId === trackId && p.id !== playerId)) {
      throw new EngineError("INVALID_ROSTER", `Track ${trackId} is already bound to another player`)
    }
    this.replacePlayer(playerId, this.sessionTimeMs(), { trackId })
    return this.drain()
  }

  processObservation(observation: EngineObservation): DomainEvent[] {
    return this.processObservations([observation])
  }

  /** Process a batch in a deterministic order: session time, track ID, observation ID. */
  processObservations(observations: readonly EngineObservation[]): DomainEvent[] {
    this.advance(this.sessionTimeMs())
    for (const observation of [...observations].sort(compareObservations)) {
      this.observe(observation)
    }
    return this.drain()
  }

  // ----------------------------------------------------------------- internals

  private emit(event: DomainEvent): void {
    this.outbox.push(event)
  }

  private drain(): DomainEvent[] {
    const events = this.outbox
    this.outbox = []
    return events
  }

  private requirePhase(expected: GamePhase): void {
    if (this.phase !== expected) {
      throw new EngineError(
        "INVALID_PHASE",
        `Operation requires phase ${expected}, current phase is ${this.phase}`,
      )
    }
  }

  private transition(from: GamePhase, to: GamePhase): void {
    if (!TRANSITIONS[from].includes(to)) {
      throw new EngineError("INVALID_TRANSITION", `Cannot transition from ${from} to ${to}`)
    }
  }

  private initPlayers(config: GameConfig, roster: readonly string[] | null = null): PlayerState[] {
    let ids: string[]
    if (roster === null) {
      ids = Array.from({ length: config.playerCount }, (_, i) => String(i + 1))
    } else {
      ids = [...roster]
      if (ids.length !== config.playerCount) {
        throw new EngineError(
          "INVALID_ROSTER",
          `Roster has ${ids.length} players, config requires ${config.playerCount}`,
        )
      }
      if (new Set(ids).size !== ids.length || ids.some((id) => id.trim() === "")) {
        throw new EngineError("INVALID_ROSTER", "Player IDs must be unique and non-blank")
      }
    }
    return ids.map(newPlayer)
  }

  private phaseDuration(phase: GamePhase): number | null {
    const c = this.config
    switch (phase) {
      case "countdown":
        return c.countdownMs
      case "green":
        return randomDuration(this.rng, c.greenMinMs, c.greenMaxMs)
      case "red_grace":
        return c.redGraceMs
      case "red":
        return randomDuration(this.rng, c.redMinMs, c.redMaxMs)
      default:
        return null
    }
  }

  private enter(phase: GamePhase, atMs: number): void {
    this.transition(this.phase, phase)
    const duration = this.phaseDuration(phase)
    if (phase === "green" && this.roundEndsAtMs === null) {
      // The round timeout and the source-loss watchdog start at the first GREEN.
      this.roundEndsAtMs = atMs + this.config.roundTimeoutMs
      this.lastValidMs = atMs
    }
    this.phase = phase
    this.phaseStartedAtMs = atMs
    this.phaseEndsAtMs = duration === null ? null : atMs + duration
    this.revision += 1
    this.emit({
      type: "phaseChanged",
      atMs,
      phase,
      startedAtMs: atMs,
      endsAtMs: this.phaseEndsAtMs,
    })
  }

  private finish(reason: RoundEndReason, atMs: number, winnerId: string | null = null): void {
    this.transition(this.phase, "finished")
    const result: RoundOutcome = { reason, winnerId, finishedAtMs: atMs }
    this.lastValidMs = null
    this.phase = "finished"
    this.phaseStartedAtMs = atMs
    this.phaseEndsAtMs = null
    this.roundEndsAtMs = null
    this.result = result
    this.revision += 1
    this.emit({ type: "roundFinished", atMs, ...result })
  }

  /** Process every due deadline in chronological order (a phase starts at its deadline). */
  private advance(nowMs: number): void {
    while (RUNNING.has(this.phase)) {
      const candidates: [number, number][] = [] // [deadline, priority]
      if (this.roundEndsAtMs !== null) candidates.push([this.roundEndsAtMs, 0])
      if (this.lastValidMs !== null) {
        candidates.push([this.lastValidMs + this.config.unknownAbortMs, 1])
      }
      if (this.phaseEndsAtMs !== null) candidates.push([this.phaseEndsAtMs, 2])
      if (candidates.length === 0) return
      const [deadline, priority] = candidates.reduce((best, c) =>
        c[0] < best[0] || (c[0] === best[0] && c[1] < best[1]) ? c : best,
      )
      if (nowMs < deadline) return
      if (priority === 0) {
        this.finish("timeout", deadline)
      } else if (priority === 1) {
        this.finish("source_unavailable", deadline)
      } else {
        const next = NEXT_PHASE[this.phase]
        if (next === undefined) return
        this.enter(next, deadline)
      }
    }
  }

  private observe(observation: EngineObservation): void {
    if (!RUNNING.has(this.phase)) return
    if (observation.sessionId !== this.sessionId) return
    const now = this.sessionTimeMs()
    if (observation.sessionTimeMs > now) return // from the future
    if (now - observation.sessionTimeMs > this.config.observationMaxAgeMs) return // stale
    if (observation.sessionTimeMs < this.phaseStartedAtMs) return // an earlier phase
    const at = observation.sessionTimeMs

    if (
      observation.quality === "valid" &&
      observation.motion !== "unknown" &&
      this.lastValidMs !== null
    ) {
      this.lastValidMs = Math.max(this.lastValidMs, at)
    }

    const view = { phase: this.phase, players: this.players, config: this.config }
    const verdict = this.rules.evaluate(view, observation)
    if (verdict.playerId !== null) {
      this.replacePlayer(verdict.playerId, at, {
        motion: observation.motion,
        quality: observation.quality,
        position: observation.position,
        zoneId: observation.zoneId,
      })
    }
    if (verdict.violation) {
      this.emit({
        type: "violation",
        atMs: at,
        playerId: verdict.playerId,
        observationId: observation.observationId,
      })
      if (verdict.playerId !== null)
        this.replacePlayer(verdict.playerId, at, { status: "eliminated" })
      const reason = this.rules.roundEndAfterViolation({
        phase: this.phase,
        players: this.players,
        config: this.config,
      })
      if (reason !== null) this.finish(reason, at)
    } else if (verdict.finish && verdict.playerId !== null) {
      this.replacePlayer(verdict.playerId, at, { status: "finished" })
      this.finish("winner", at, verdict.playerId)
    }
  }

  /** Update one player; emits playerUpdated and bumps the revision only on a real change. */
  private replacePlayer(playerId: string, atMs: number, changes: Partial<PlayerState>): void {
    const index = this.players.findIndex((p) => p.id === playerId)
    if (index < 0) return
    const updated: PlayerState = { ...this.players[index], ...changes }
    if (samePlayer(updated, this.players[index])) return
    this.players = [...this.players.slice(0, index), updated, ...this.players.slice(index + 1)]
    this.revision += 1
    this.emit({ type: "playerUpdated", atMs, player: updated })
  }
}
