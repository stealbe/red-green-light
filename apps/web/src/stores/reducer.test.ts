import { describe, expect, it } from "vitest"
import type { GameSnapshot, PlayerState, ServerEvent, SourceStatus } from "@/types/contracts"
import { initialStreamState, reduceEvent, reduceRestSnapshot, type StreamState } from "./reducer"

const source: SourceStatus = {
  mode: "mock",
  sourceId: "mock-1",
  state: "ready",
  capabilities: {
    rawCsi: false,
    zoneMotion: true,
    personMotion: true,
    tracking: true,
    position: false,
  },
  message: "mock scenario: still",
}

function snapshot(overrides: Partial<GameSnapshot> = {}): GameSnapshot {
  return {
    schemaVersion: 1,
    sessionId: "s-1",
    revision: 1,
    phase: "green",
    gameMode: "B",
    sourceMode: "mock",
    sessionTimeMs: 1500,
    phaseEndsAtSessionMs: 3000,
    roundEndsAtSessionMs: 61000,
    players: [player()],
    zoneMotion: "unknown",
    result: null,
    lastEventSequence: 10,
    ...overrides,
  }
}

function player(overrides: Partial<PlayerState> = {}): PlayerState {
  return {
    id: "1",
    trackId: null,
    status: "active",
    motion: "unknown",
    quality: "unavailable",
    position: null,
    zoneId: null,
    ...overrides,
  }
}

function event<T extends ServerEvent["type"]>(
  type: T,
  sequence: number,
  data: Extract<ServerEvent, { type: T }>["data"],
): ServerEvent {
  return {
    schemaVersion: 1,
    type,
    sequence,
    sessionId: "s-1",
    timestampMs: 0,
    sessionTimeMs: 1500,
    data,
  } as ServerEvent
}

function connected(): StreamState {
  const first = event("system.snapshot", 10, { game: snapshot(), source })
  return reduceEvent(initialStreamState, first, 100).state
}

describe("reduceEvent", () => {
  it("replaces the state on a snapshot and remembers its sequence", () => {
    const state = connected()
    expect(state.game?.phase).toBe("green")
    expect(state.source?.state).toBe("ready")
    expect(state.lastSequence).toBe(10)
    expect(state.gameReceivedAtMs).toBe(100)
  })

  it("ignores events before the first snapshot", () => {
    const result = reduceEvent(initialStreamState, event("game.state", 1, snapshot()), 0)
    expect(result.state).toBe(initialStreamState)
    expect(result.resync).toBe(false)
  })

  it("applies the next event in order", () => {
    const next = snapshot({ phase: "red", revision: 2, lastEventSequence: 11 })
    const { state, resync } = reduceEvent(connected(), event("game.state", 11, next), 200)
    expect(resync).toBe(false)
    expect(state.game?.phase).toBe("red")
    expect(state.lastSequence).toBe(11)
    expect(state.gameReceivedAtMs).toBe(200)
  })

  it("ignores duplicates and old sequences", () => {
    const base = connected()
    const dup = reduceEvent(
      base,
      event("game.state", 10, snapshot({ phase: "red", lastEventSequence: 10 })),
      1,
    )
    expect(dup.state).toBe(base)
    expect(dup.resync).toBe(false)
    const old = reduceEvent(base, event("game.state", 3, snapshot({ phase: "red" })), 1)
    expect(old.state).toBe(base)
  })

  it("requests a resync on a sequence gap instead of guessing", () => {
    const base = connected()
    const result = reduceEvent(base, event("game.state", 12, snapshot({ phase: "red" })), 1)
    expect(result.resync).toBe(true)
    expect(result.state).toBe(base)
  })

  it("heartbeats do not advance the sequence but expose a missed event", () => {
    const base = connected()
    const ok = reduceEvent(
      base,
      event("system.heartbeat", 10, { serverTimeMs: 1, latestSequence: 10, health: "degraded" }),
      1,
    )
    expect(ok.resync).toBe(false)
    expect(ok.state.lastSequence).toBe(10)
    expect(ok.state.health).toBe("degraded")
    const missed = reduceEvent(
      base,
      event("system.heartbeat", 14, { serverTimeMs: 1, latestSequence: 14, health: "ok" }),
      1,
    )
    expect(missed.resync).toBe(true)
  })

  it("merges player.updated into the roster", () => {
    const updated = player({ motion: "move", quality: "valid" })
    const { state } = reduceEvent(connected(), event("player.updated", 11, updated), 1)
    expect(state.game?.players[0]).toMatchObject({ motion: "move", quality: "valid" })
  })

  it("logs violations and finished rounds, newest first", () => {
    let state = connected()
    state = reduceEvent(
      state,
      event("game.violation", 11, { playerId: "1", phase: "red", observationId: "o-1" }),
      1,
    ).state
    state = reduceEvent(
      state,
      event("game.finished", 12, {
        reason: "violation",
        winnerId: null,
        finishedAtSessionMs: 3600,
      }),
      1,
    ).state
    expect(state.log.map((l) => l.id)).toEqual([12, 11])
    // structured entries: the text is built at render time in the current language
    expect(state.log[1]).toMatchObject({ kind: "violation", playerId: "1" })
    expect(state.log[0]).toMatchObject({ kind: "finished", reason: "violation", winnerId: null })
  })

  it("keeps the log bounded", () => {
    let state = connected()
    for (let seq = 11; seq < 90; seq++) {
      state = reduceEvent(
        state,
        event("game.violation", seq, { playerId: null, phase: "red", observationId: `o-${seq}` }),
        1,
      ).state
    }
    expect(state.log).toHaveLength(50)
    expect(state.log[0].id).toBe(89)
  })

  it("tracks source updates, observations and errors", () => {
    let state = connected()
    state = reduceEvent(state, event("source.updated", 11, { ...source, state: "error" }), 1).state
    expect(state.source?.state).toBe("error")
    state = reduceEvent(
      state,
      event("system.error", 12, { code: "SOURCE_UNAVAILABLE", message: "lost", recoverable: true }),
      1,
    ).state
    expect(state.error).toEqual({ code: "SOURCE_UNAVAILABLE", message: "lost" })
    expect(state.log[0]).toMatchObject({ kind: "error", code: "SOURCE_UNAVAILABLE" })
    const fresh = reduceEvent(state, event("system.snapshot", 20, { game: snapshot(), source }), 1)
    expect(fresh.state.error).toBeNull()
  })
})

describe("reduceRestSnapshot", () => {
  it("applies a reply that is at least as recent as the stream", () => {
    const base = connected()
    const reply = snapshot({ phase: "countdown", revision: 5, lastEventSequence: 13 })
    const state = reduceRestSnapshot(base, reply, 300)
    expect(state.game?.phase).toBe("countdown")
    expect(state.lastSequence).toBe(13)
    // the stream events the reply already covers are now duplicates
    const covered = reduceEvent(state, event("game.state", 12, snapshot({ phase: "red" })), 1)
    expect(covered.state).toBe(state)
  })

  it("ignores a stale reply that arrives after newer stream events", () => {
    const base = reduceEvent(
      connected(),
      event("game.state", 11, snapshot({ phase: "red", revision: 4, lastEventSequence: 11 })),
      1,
    ).state
    const stale = snapshot({ phase: "countdown", revision: 2, lastEventSequence: 9 })
    expect(reduceRestSnapshot(base, stale, 5)).toBe(base)
  })

  it("accepts the first snapshot when the store is empty", () => {
    const state = reduceRestSnapshot(initialStreamState, snapshot(), 7)
    expect(state.game?.sessionId).toBe("s-1")
  })
})

describe("device.updated", () => {
  const display = {
    light: "green" as const,
    phase: "green" as const,
    remainingMs: 1500,
    soundCue: "green" as const,
    message: null,
    winnerId: null,
  }

  it("stores the device state and remembers the latest audible cue", () => {
    const { state } = reduceEvent(
      connected(),
      event("device.updated", 11, { connected: true, display, errorCode: null }),
      500,
    )
    expect(state.device?.display?.light).toBe("green")
    expect(state.deviceReceivedAtMs).toBe(500)
    expect(state.lastCue).toEqual({ cue: "green", sequence: 11, atMs: 500 })
  })

  it("keeps the previous cue when a later update is silent", () => {
    let state = reduceEvent(
      connected(),
      event("device.updated", 11, { connected: true, display, errorCode: null }),
      500,
    ).state
    state = reduceEvent(
      state,
      event("device.updated", 12, {
        connected: true,
        display: { ...display, soundCue: "none" },
        errorCode: null,
      }),
      900,
    ).state
    expect(state.lastCue?.sequence).toBe(11)
    expect(state.deviceReceivedAtMs).toBe(900)
  })

  it("shows a disconnected device with its error code", () => {
    const { state } = reduceEvent(
      connected(),
      event("device.updated", 11, { connected: false, display: null, errorCode: "LINK_DOWN" }),
      1,
    )
    expect(state.device).toMatchObject({ connected: false, errorCode: "LINK_DOWN" })
  })

  it("follows the same ordering rules as every other event", () => {
    const base = connected()
    const gap = reduceEvent(
      base,
      event("device.updated", 15, { connected: true, display: null, errorCode: null }),
      1,
    )
    expect(gap.resync).toBe(true)
    expect(gap.state.device).toBeNull()
  })
})

describe("history for diagnostics", () => {
  const countdown = snapshot({
    phase: "countdown",
    sessionTimeMs: 100,
    phaseEndsAtSessionMs: 1000,
    lastEventSequence: 10,
  })

  function from(first: GameSnapshot) {
    return reduceEvent(initialStreamState, event("system.snapshot", 10, { game: first, source }), 1)
      .state
  }

  it("chains phases on the previous deadline, so boundaries stay exact", () => {
    let state = from(countdown)
    expect(state.history.spans).toEqual([{ phase: "countdown", startMs: 0, endMs: 1000 }])
    const green = snapshot({ phase: "green", sessionTimeMs: 1030, phaseEndsAtSessionMs: 3000 })
    state = reduceEvent(state, event("game.state", 11, green), 2).state
    const red = snapshot({ phase: "red", sessionTimeMs: 3540, phaseEndsAtSessionMs: 4500 })
    state = reduceEvent(state, event("game.state", 12, red), 3).state
    expect(state.history.spans).toEqual([
      { phase: "countdown", startMs: 0, endMs: 1000 },
      { phase: "green", startMs: 1000, endMs: 3000 },
      { phase: "red", startMs: 3000, endMs: 4500 },
    ])
  })

  it("does not add a span for a snapshot of the same phase", () => {
    let state = from(countdown)
    state = reduceEvent(
      state,
      event("game.state", 11, snapshot({ ...countdown, revision: 4 })),
      2,
    ).state
    expect(state.history.spans).toHaveLength(1)
  })

  it("ends the current span early when the round is cut short", () => {
    let state = from(snapshot({ phase: "red", sessionTimeMs: 3600, phaseEndsAtSessionMs: 4500 }))
    const finished = snapshot({
      phase: "finished",
      sessionTimeMs: 4010,
      phaseEndsAtSessionMs: null,
      result: { reason: "violation", winnerId: null, finishedAtSessionMs: 4000 },
    })
    state = reduceEvent(state, event("game.state", 11, finished), 2).state
    expect(state.history.spans).toEqual([
      { phase: "red", startMs: 3600, endMs: 4000 },
      { phase: "finished", startMs: 4000, endMs: null },
    ])
  })

  it("collects sampled observations (bounded) and violations, and resets on a new round", () => {
    let state = from(countdown)
    for (let seq = 11; seq < 11 + 700; seq++) {
      const observation = {
        observationId: `o-${seq}`,
        sessionId: "s-1",
        sourceId: "mock-1",
        sequence: seq,
        sessionTimeMs: seq * 10,
        scope: "zone" as const,
        trackId: null,
        motion: "still" as const,
        confidence: 0.9,
        quality: "valid" as const,
        zoneId: null,
      }
      state = reduceEvent(state, event("detection.result", seq, observation), 2).state
    }
    expect(state.history.samples).toHaveLength(600)
    expect(state.history.samples.at(-1)?.t).toBe(710 * 10)

    state = reduceEvent(
      state,
      event("game.violation", 711, { playerId: "1", phase: "red", observationId: "o-1" }),
      2,
    ).state
    expect(state.history.violations).toEqual([{ t: 1500, playerId: "1" }])

    state = reduceEvent(
      state,
      event("game.started", 712, { sessionId: "s-2", config: {} as never }),
      2,
    ).state
    expect(state.history.samples).toEqual([])
    expect(state.history.violations).toEqual([])
  })

  it("starts from nothing in IDLE", () => {
    const idle = snapshot({
      phase: "idle",
      sessionId: null,
      sessionTimeMs: null,
      phaseEndsAtSessionMs: null,
      roundEndsAtSessionMs: null,
      players: [],
    })
    expect(from(idle).history.spans).toEqual([])
  })
})

describe("event log", () => {
  it("starts fresh when a new round starts", () => {
    let state = connected()
    state = reduceEvent(
      state,
      event("game.violation", 11, { playerId: "1", phase: "red", observationId: "o-1" }),
      1,
    ).state
    expect(state.log).toHaveLength(1)
    state = reduceEvent(
      state,
      event("game.started", 12, { sessionId: "s-2", config: {} as never }),
      2,
    ).state
    expect(state.log.map((entry) => entry.kind)).toEqual(["roundStarted"])
  })
})
