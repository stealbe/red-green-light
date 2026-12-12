import { CsiLab } from "@/csi/lab"
import {
  EngineError,
  GameEngine,
  monotonicClock,
  type Clock,
  type DomainEvent,
  type EngineObservation,
  type EngineState,
} from "@/engine"
import { ApiError } from "@/services/api"
import type { Backend } from "@/services/backend"
import type { Transport } from "@/services/ws"
import type {
  DatasetInfo,
  DeviceStatus,
  GameConfig,
  GameSnapshot,
  MotionState,
  ServerEvent,
  SourceMode,
  SourceStatus,
} from "@/types/contracts"
import { VirtualDevice, type DeviceUpdate } from "./deviceModel"
import {
  CsiSource,
  MOCK_SCENARIOS,
  MockSource,
  ReplaySource,
  bundledScenarios,
  datasetInfo,
  type DemoSource,
  type MockScenario,
  type PollResult,
  type Scenario,
} from "./sources"
import { DEMO_CONFIG, validateConfig } from "./validate"

const RUNNING = new Set(["countdown", "green", "red_grace", "red"])
/** Phases in which the visitor's "move" makes the simulated person walk. */
const WALKABLE = new Set(["idle", "green", "red_grace", "red"])
const DETECTION_INTERVAL_MS = 200
/** Phase codes the radio-channel views use to colour their time axis. */
const PHASE_CODE = { idle: 0, countdown: 1, green: 2, red_grace: 3, red: 4, finished: 5 } as const

export interface DemoOptions {
  clock?: Clock
  scenarios?: Scenario[]
  config?: GameConfig
  /** Wall-clock timestamp for event envelopes. */
  now?: () => number
  /** Run the internal 50 ms loop; tests drive `step()` themselves. */
  autoRun?: boolean
  tickMs?: number
  /** Empty-room calibration of the synthetic radio channel; 0 = instant (tests). */
  calibrationMs?: number
}

/**
 * The whole backend, in the browser: coordinator + mock/replay sources + virtual controller, wired
 * to the (ported) game engine. It speaks the same Backend/Transport contracts as the HTTP client
 * and WebSocket, so the real dashboard components run unchanged on the landing page. Nothing
 * leaves the page: there is no network access of any kind.
 */
export class DemoServer implements Backend {
  private readonly engine: GameEngine
  private readonly clock: Clock
  private readonly scenarios: Scenario[]
  private readonly now: () => number
  private readonly tickMs: number
  private readonly device = new VirtualDevice()
  private readonly listeners = new Set<(event: ServerEvent) => void>()
  /** The synthetic radio channel; the landing page draws it. */
  readonly lab: CsiLab

  private source: DemoSource
  private sourceStatus: SourceStatus
  private sourceRunning = false
  private sequence = 0
  private sessionCounter = 0
  private lastObservationSequence = -1
  private zoneMotion: MotionState = "unknown"
  private readonly lastDetection = new Map<string, number>()
  private lastDeviceKey: string | null = null
  private timer: ReturnType<typeof setInterval> | null = null
  /** Lanes whose "move" the visitor is holding (see driveLane). */
  private readonly wantsToMove = new Map<string, boolean>()

  constructor(options: DemoOptions = {}) {
    this.clock = options.clock ?? monotonicClock
    this.scenarios = options.scenarios ?? bundledScenarios()
    this.now = options.now ?? Date.now
    this.tickMs = options.tickMs ?? 50
    this.engine = new GameEngine("session-0", options.config ?? DEMO_CONFIG, this.clock)
    this.lab = new CsiLab({ calibrationMs: options.calibrationMs })
    this.source = new CsiSource(this.lab)
    this.sourceStatus = this.describeSource(this.source)
    this.syncSource()
    if (options.autoRun ?? true) this.run()
  }

  // ----------------------------------------------------------------------- lifecycle

  run(): void {
    if (this.timer === null) this.timer = setInterval(() => this.step(), this.tickMs)
  }

  dispose(): void {
    if (this.timer !== null) clearInterval(this.timer)
    this.timer = null
    this.listeners.clear()
  }

  /** One scheduler iteration: due deadlines, then whatever the source has produced. */
  step(): void {
    // The radio channel runs all the time, round or not.
    this.source.advance?.(this.clock.nowMs())
    this.lab.setPhase(PHASE_CODE[this.engine.currentPhase])
    this.updateSourceReadiness()
    this.publishDomain(this.engine.tick())
    this.freezeOutPlayers()
    this.applyMotion()
    if (!this.isRunning() || !this.sourceRunning) return
    const poll: PollResult = this.source.poll(this.engine.sessionTimeMs())
    for (const raw of poll.observations) {
      if (!this.isRunning()) break
      this.ingest(raw)
    }
    this.freezeOutPlayers()
    this.applyMotion()
    if (poll.ended && this.isRunning()) this.sourceLost("The source stream ended.")
    if (!this.isRunning()) this.sourceRunning = false
  }

  /**
   * An eliminated player cannot move any more, and a player who reached the finish cannot walk
   * back: until the next round (reset) they stand where they are and ignore the controls.
   */
  private freezeOutPlayers(): void {
    if (!(this.source instanceof CsiSource)) return
    if (this.engine.currentPhase === "idle") {
      this.lab.release() // a reset round: everybody may walk again
      return
    }
    for (const player of this.engine.getState().players) {
      if (player.trackId && player.status !== "active") this.lab.lock(player.trackId)
    }
  }

  // -------------------------------------------------------------------------- transport

  readonly connect: Transport = (handlers) => {
    let closed = false
    const listener = (event: ServerEvent) => {
      if (!closed) handlers.onEvent(event)
    }
    const open = () => {
      if (closed) return
      handlers.onStatus("live")
      handlers.onEvent(this.snapshotEvent())
      this.listeners.add(listener)
    }
    handlers.onStatus("connecting")
    const timer = setTimeout(open, 0)
    return {
      reconnect: () => {
        this.listeners.delete(listener)
        open()
      },
      close: () => {
        closed = true
        clearTimeout(timer)
        this.listeners.delete(listener)
      },
    }
  }

  // ----------------------------------------------------------------- visitor interaction

  /** Lanes the visitor can drive ("zone" in B, "track-N" in A); empty for scripted sources. */
  interactiveLanes(): string[] {
    return this.source instanceof CsiSource ? this.source.laneIds() : []
  }

  /**
   * The visitor holds or releases "move" for a lane (only the CSI source reacts). This is what the
   * visitor WANTS; whether the person in the room walks also depends on the phase (applyMotion):
   * nobody walks during the countdown or after the round is over, and a button still held when
   * GREEN comes makes the person start walking then.
   */
  driveLane(lane: string, change: { moving?: boolean }): void {
    if (!(this.source instanceof CsiSource) || change.moving === undefined) return
    this.wantsToMove.set(lane, change.moving)
    this.applyMotion()
  }

  /** Before a round (to try the channel), and in GREEN / RED: the phases a player may act in. */
  private walkingAllowed(): boolean {
    return WALKABLE.has(this.engine.currentPhase)
  }

  private applyMotion(): void {
    if (!(this.source instanceof CsiSource)) return
    const allowed = this.walkingAllowed()
    for (const lane of this.source.laneIds()) {
      this.lab.setMoving(lane, allowed && (this.wantsToMove.get(lane) ?? false))
    }
  }

  /** 0 (none) .. 3 (very strong): raises the radio noise floor of the synthetic channel. */
  setInterference(level: number): void {
    this.lab.setInterference(level)
  }

  // -------------------------------------------------------------------------- Backend

  async start(roster?: string[]): Promise<GameSnapshot> {
    if (this.engine.currentPhase !== "idle") {
      throw new ApiError(409, "INVALID_PHASE", "Reset the round before starting.")
    }
    const config = this.configForRoster(roster)
    this.requireCompatibleSource(config)
    if (this.sourceStatus.state !== "ready") {
      throw new ApiError(409, "SOURCE_NOT_READY", "The source is not ready.")
    }
    if (JSON.stringify(config) !== JSON.stringify(this.engine.getConfig())) {
      this.guard(() => this.engine.configure(config))
    }
    const trackIds =
      config.gameMode === "A" ? this.source.trackIds(config.playerCount) : ([] as string[])
    if (trackIds === null) {
      throw new ApiError(
        409,
        "IDENTITY_UNVERIFIED",
        "Mode A needs a verified track-to-player association for this source.",
      )
    }
    this.source.begin({
      gameMode: config.gameMode,
      playerCount: config.playerCount,
      finishZoneId: config.finishZoneId,
    })
    this.resetRoundState()
    this.sessionCounter += 1
    const events = this.guard(() => {
      const started = this.engine.start(roster ?? null, `session-${this.sessionCounter}`)
      const players = this.engine.getState().players
      players.forEach((player, index) => {
        if (trackIds[index] !== undefined) {
          started.push(...this.engine.bindTrack(player.id, trackIds[index]))
        }
      })
      return started
    })
    this.publishDomain(events)
    this.sourceRunning = true
    return this.snapshot()
  }

  async stop(): Promise<GameSnapshot> {
    this.publishDomain(this.guard(() => this.engine.stop()))
    this.sourceRunning = this.isRunning()
    return this.snapshot()
  }

  async reset(): Promise<GameSnapshot> {
    const events = this.guard(() => this.engine.reset())
    this.resetRoundState()
    this.sourceRunning = false
    this.publishDomain(events)
    return this.snapshot()
  }

  async finish(): Promise<GameSnapshot> {
    this.publishDomain(this.guard(() => this.engine.confirmFinish()))
    this.sourceRunning = this.isRunning()
    return this.snapshot()
  }

  async getConfig(): Promise<GameConfig> {
    return this.engine.getConfig()
  }

  async setConfig(config: GameConfig): Promise<GameConfig> {
    const problem = validateConfig(config)
    if (problem) throw new ApiError(422, "VALIDATION_ERROR", problem)
    if (config.sourceMode !== this.sourceStatus.mode) {
      throw new ApiError(
        400,
        "SOURCE_MODE_MISMATCH",
        "Change the source mode through the source selector, not the config.",
      )
    }
    this.guard(() => this.engine.configure(config))
    this.syncSource()
    this.publishState()
    return config
  }

  async getDevice(): Promise<DeviceStatus> {
    return this.device.status()
  }

  async setVirtualLink(up: boolean): Promise<DeviceStatus> {
    // the CSI receiver is the tower: when its link is down, its measurements are gone too
    this.lab.setSignal(up)
    this.publishDevice(this.device.setLink(up))
    return this.device.status()
  }

  async getDatasets(): Promise<DatasetInfo[]> {
    return this.scenarios.map(datasetInfo)
  }

  async getSourceModes(): Promise<SourceMode[]> {
    return ["mock", "replay"] // the simulator has no radio
  }

  async selectSource(
    mode: SourceMode,
    target: { scenarioId?: string; datasetId?: string } = {},
  ): Promise<SourceStatus> {
    if (this.engine.currentPhase !== "idle") {
      throw new ApiError(409, "INVALID_PHASE", "The source can only change in IDLE.")
    }
    let next: DemoSource
    if (mode === "mock") {
      const scenario = target.scenarioId ?? "interactive"
      if (!(MOCK_SCENARIOS as readonly string[]).includes(scenario)) {
        throw new ApiError(404, "UNKNOWN_SCENARIO", `Unknown mock scenario: ${scenario}`)
      }
      next =
        scenario === "interactive"
          ? new CsiSource(this.lab) // the same lab: its calibration is kept
          : new MockSource(scenario as MockScenario)
    } else if (mode === "replay") {
      if (!target.datasetId)
        throw new ApiError(400, "DATASET_REQUIRED", "Replay needs a datasetId.")
      const found = this.scenarios.find((s) => s.manifest.scenarioId === target.datasetId)
      if (!found) throw new ApiError(404, "UNKNOWN_DATASET", `Unknown dataset: ${target.datasetId}`)
      next = new ReplaySource(found)
    } else {
      throw new ApiError(409, "UNSUPPORTED_SOURCE", `Source mode '${mode}' is not available here.`)
    }
    this.source = next
    this.syncSource()
    this.sourceStatus = this.describeSource(next)
    this.publish("source.updated", this.sourceStatus)
    const config = this.engine.getConfig()
    if (config.sourceMode !== mode) {
      this.guard(() => this.engine.configure({ ...config, sourceMode: mode }))
      this.publishState()
    }
    return this.sourceStatus
  }

  // ------------------------------------------------------------------------- internals

  private isRunning(): boolean {
    return RUNNING.has(this.engine.currentPhase)
  }

  private describeSource(source: DemoSource): SourceStatus {
    return {
      mode: source.mode,
      sourceId: source.sourceId,
      state: source.ready?.() === false ? "calibrating" : "ready",
      capabilities: source.capabilities(),
      message: source.describe(),
    }
  }

  /** Tell the source what the next round looks like (lanes for the radio links, etc.). */
  private syncSource(): void {
    const config = this.engine.getConfig()
    this.source.prepare?.({
      gameMode: config.gameMode,
      playerCount: config.playerCount,
      finishZoneId: config.finishZoneId,
    })
  }

  /** A calibrating source becomes ready on its own; that is announced like any source change. */
  private updateSourceReadiness(): void {
    if (this.sourceStatus.state !== "calibrating" || this.source.ready?.() === false) return
    this.sourceStatus = { ...this.sourceStatus, state: "ready" }
    this.publish("source.updated", this.sourceStatus)
  }

  private guard<T>(action: () => T): T {
    try {
      return action()
    } catch (error) {
      if (!(error instanceof EngineError)) throw error
      const status = error.code === "INVALID_ROSTER" ? 400 : 409
      throw new ApiError(status, error.code, error.message)
    }
  }

  private configForRoster(roster: string[] | undefined): GameConfig {
    const config = this.engine.getConfig()
    if (!roster || roster.length === config.playerCount) return config
    const next = { ...config, playerCount: roster.length }
    if (validateConfig(next) !== null) {
      throw new ApiError(400, "INVALID_ROSTER", "Roster size is invalid for the selected mode.")
    }
    return next
  }

  private requireCompatibleSource(config: GameConfig): void {
    const caps = this.sourceStatus.capabilities
    const supported =
      config.gameMode === "B"
        ? caps.zoneMotion || caps.personMotion
        : caps.personMotion && caps.tracking
    if (!supported) {
      throw new ApiError(
        409,
        "UNSUPPORTED_CAPABILITY",
        `The source cannot provide the capabilities required by mode ${config.gameMode}.`,
      )
    }
  }

  private resetRoundState(): void {
    this.lastObservationSequence = -1
    this.zoneMotion = "unknown"
    this.lastDetection.clear()
  }

  /** Admit one observation: drop sequence duplicates, publish a sampled detection, feed the engine. */
  private ingest(raw: PollResult["observations"][number]): void {
    if (raw.sequence <= this.lastObservationSequence) return
    this.lastObservationSequence = raw.sequence
    const state = this.engine.getState()
    const observation: EngineObservation = {
      ...raw,
      sessionId: state.sessionId,
      observationId: `${this.source.sourceId}-s${this.sessionCounter}-${raw.sequence}`,
    }
    if (observation.scope === "zone") {
      this.zoneMotion = observation.quality === "valid" ? observation.motion : "unknown"
    }
    this.publishDetection(observation)
    this.publishDomain(this.engine.processObservation(observation))
  }

  private sourceLost(message: string): void {
    const events = this.engine.stop("source_unavailable")
    this.sourceStatus = { ...this.sourceStatus, state: "error", message }
    this.publish("source.updated", this.sourceStatus)
    this.publish("system.error", { code: "SOURCE_UNAVAILABLE", message, recoverable: true })
    this.publishDomain(events)
  }

  // -------------------------------------------------------------------------- publishing

  private snapshot(lastEventSequence = this.sequence): GameSnapshot {
    return buildSnapshot(
      this.engine.getState(),
      this.engine.getConfig(),
      this.zoneMotion,
      lastEventSequence,
    )
  }

  private snapshotEvent(): ServerEvent {
    return this.envelope("system.snapshot", this.sequence, {
      game: this.snapshot(),
      source: this.sourceStatus,
    })
  }

  private envelope(type: string, sequence: number, data: unknown, at?: number): ServerEvent {
    const idle = this.engine.currentPhase === "idle"
    const state = this.engine.getState()
    return {
      schemaVersion: 1,
      type,
      sequence,
      sessionId: idle ? null : state.sessionId,
      timestampMs: this.now(),
      sessionTimeMs: idle ? null : Math.max(0, at ?? state.sessionTimeMs),
      data,
    } as ServerEvent
  }

  private publish(type: string, data: unknown, at?: number): void {
    this.sequence += 1
    this.emit(this.envelope(type, this.sequence, data, at))
  }

  private emit(event: ServerEvent): void {
    for (const listener of [...this.listeners]) listener(event)
  }

  private publishState(): void {
    this.sequence += 1
    const snapshot = this.snapshot(this.sequence)
    this.emit(this.envelope("game.state", this.sequence, snapshot))
    this.publishDevice(this.device.onSnapshot(snapshot))
  }

  private publishDomain(events: DomainEvent[]): void {
    if (events.length === 0) return
    for (const event of events) {
      switch (event.type) {
        case "gameStarted":
          this.publish(
            "game.started",
            { sessionId: event.sessionId, config: this.engine.getConfig() },
            event.atMs,
          )
          break
        case "playerUpdated":
          this.publish("player.updated", event.player, event.atMs)
          break
        case "violation":
          this.publish(
            "game.violation",
            { playerId: event.playerId, phase: "red", observationId: event.observationId },
            event.atMs,
          )
          this.publishDevice(this.device.onViolation())
          break
        case "roundFinished":
          this.publish(
            "game.finished",
            {
              reason: event.reason,
              winnerId: event.winnerId,
              finishedAtSessionMs: event.finishedAtMs,
            },
            event.atMs,
          )
          break
        default:
          break // phase changes and resets are conveyed by game.state
      }
    }
    this.publishState()
  }

  private publishDetection(observation: EngineObservation): void {
    const lane = `${this.source.sourceId}:${observation.trackId ?? ""}`
    const last = this.lastDetection.get(lane)
    if (last !== undefined && observation.sessionTimeMs - last < DETECTION_INTERVAL_MS) return
    this.lastDetection.set(lane, observation.sessionTimeMs)
    this.publish(
      "detection.result",
      {
        schemaVersion: 1,
        ...observation,
        sourceId: this.source.sourceId,
        timestampMs: this.now(),
        confidence: observation.quality === "valid" ? 0.9 : null,
      },
      observation.sessionTimeMs,
    )
  }

  /** Publish a device update only when something visible changed (or a sound cue fired). */
  private publishDevice(update: DeviceUpdate | null): void {
    if (update === null) return
    const { display, connected, errorCode } = update.status
    const key = JSON.stringify([connected, errorCode, display && { ...display, remainingMs: null }])
    if (key === this.lastDeviceKey && !update.momentary) return
    this.lastDeviceKey = key
    this.publish("device.updated", update.status)
  }
}

export function buildSnapshot(
  state: EngineState,
  config: GameConfig,
  zoneMotion: MotionState,
  lastEventSequence: number,
): GameSnapshot {
  if (state.phase === "idle") {
    return {
      schemaVersion: 1,
      sessionId: null,
      revision: state.revision,
      phase: "idle",
      gameMode: config.gameMode,
      sourceMode: config.sourceMode,
      sessionTimeMs: null,
      phaseEndsAtSessionMs: null,
      roundEndsAtSessionMs: null,
      players: [],
      zoneMotion: "unknown",
      result: null,
      lastEventSequence,
    }
  }
  return {
    schemaVersion: 1,
    sessionId: state.sessionId,
    revision: state.revision,
    phase: state.phase,
    gameMode: config.gameMode,
    sourceMode: config.sourceMode,
    sessionTimeMs: Math.max(0, state.sessionTimeMs),
    phaseEndsAtSessionMs: state.phaseEndsAtMs,
    roundEndsAtSessionMs: state.roundEndsAtMs,
    players: state.players,
    zoneMotion,
    result: state.result && {
      reason: state.result.reason,
      winnerId: state.result.winnerId,
      finishedAtSessionMs: state.result.finishedAtMs,
    },
    lastEventSequence,
  }
}
