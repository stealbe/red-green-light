import { afterEach, describe, expect, it, vi } from "vitest"
import { ManualClock } from "@/engine"
import { ApiError } from "@/services/api"
import type { GameConfig, ServerEvent } from "@/types/contracts"
import { DemoServer } from "./server"
import { bundledScenarios, type Scenario } from "./sources"
import { DEMO_CONFIG } from "./validate"

// Fixed schedule (session ms): COUNTDOWN [0,1000) GREEN [1000,3000) GRACE [3000,3500)
// RED [3500,4500) GREEN [4500,6500) GRACE [6500,7000) RED [7000,8000)
const FAST: GameConfig = {
  ...DEMO_CONFIG,
  countdownMs: 1000,
  greenMinMs: 2000,
  greenMaxMs: 2000,
  redGraceMs: 500,
  redMinMs: 1000,
  redMaxMs: 1000,
  seed: 1,
}

const servers: DemoServer[] = []

function setup(
  options: { scenarios?: Scenario[]; config?: GameConfig; calibrationMs?: number } = {},
) {
  const clock = new ManualClock(1_000_000)
  const server = new DemoServer({
    clock,
    autoRun: false,
    now: () => 1_700_000_000_000,
    config: options.config ?? FAST,
    scenarios: options.scenarios,
    calibrationMs: options.calibrationMs ?? 0, // instant: most tests are about the game
  })
  servers.push(server)
  const events: ServerEvent[] = []
  server.connect({ onEvent: (event) => events.push(event), onStatus: () => {} })
  /** Advance the session clock in 50 ms steps, like the live loop. */
  const run = (ms: number) => {
    for (let elapsed = 0; elapsed < ms; elapsed += 50) {
      clock.advance(50)
      server.step()
    }
  }
  const runTo = (sessionMs: number) => run(sessionMs - server["engine"].sessionTimeMs())
  const types = () => events.map((e) => e.type)
  return { server, clock, events, run, runTo, types }
}

async function ready(events: ServerEvent[]) {
  await new Promise((resolve) => setTimeout(resolve, 0))
  expect(events[0]?.type).toBe("system.snapshot")
}

afterEach(() => {
  while (servers.length) servers.pop()?.dispose()
  vi.unstubAllGlobals()
})

async function expectApiError(promise: Promise<unknown>, status: number, code: string) {
  const error = await promise.then(
    () => null,
    (caught: unknown) => caught,
  )
  expect(error).toBeInstanceOf(ApiError)
  expect({ status: (error as ApiError).status, code: (error as ApiError).code }).toEqual({
    status,
    code,
  })
}

describe("connection and event stream", () => {
  it("sends a snapshot first, then strictly consecutive events", async () => {
    const { server, events, run } = setup()
    await ready(events)
    const snapshot = events[0] as Extract<ServerEvent, { type: "system.snapshot" }>
    expect(snapshot.data.game.phase).toBe("idle")
    expect(snapshot.data.source.state).toBe("ready")
    expect(snapshot.sequence).toBe(snapshot.data.game.lastEventSequence)

    await server.start()
    run(5000)
    const sequences = events.slice(1).map((e) => e.sequence)
    expect(sequences.length).toBeGreaterThan(5)
    expect(sequences).toEqual(sequences.map((_, i) => snapshot.sequence + 1 + i))
    for (const event of events) {
      if (event.type === "game.state") expect(event.sequence).toBe(event.data.lastEventSequence)
    }
  })

  it("resends a fresh snapshot on reconnect and stops after close", async () => {
    const { server } = setup()
    const received: string[] = []
    const connection = server.connect({
      onEvent: (e) => received.push(e.type),
      onStatus: () => {},
    })
    await new Promise((resolve) => setTimeout(resolve, 0))
    connection.reconnect()
    expect(received).toEqual(["system.snapshot", "system.snapshot"])
    connection.close()
    await server.start()
    expect(received).toHaveLength(2)
  })

  it("never touches the network", async () => {
    const fetchSpy = vi.fn(() => {
      throw new Error("network access is not allowed in the demo")
    })
    vi.stubGlobal("fetch", fetchSpy)
    const { server, run } = setup()
    await server.selectSource("replay", { datasetId: "b-red-violation" })
    await server.start()
    run(5000)
    expect(fetchSpy).not.toHaveBeenCalled()
  })
})

describe("mode B", () => {
  it("a moving mock violates in the first RED and ends the round", async () => {
    const { server, events, run, types } = setup()
    await ready(events)
    await server.selectSource("mock", { scenarioId: "move" })
    await server.start()
    run(5000)
    const result = (await server.stop()).result
    expect(result).toMatchObject({ reason: "violation", winnerId: null })
    expect(result?.finishedAtSessionMs).toBeGreaterThanOrEqual(3500)
    expect(types()).toContain("game.violation")
    expect(types().filter((t) => t === "game.finished")).toHaveLength(1)
    const violation = events.find((e) => e.type === "game.violation")
    expect(violation?.data).toMatchObject({ playerId: "1", phase: "red" })
  })

  it("the visitor can move in GREEN and the grace period, but not in RED", async () => {
    const { server, run, runTo } = setup()
    await server.start()
    runTo(1200)
    server.driveLane("zone", { moving: true })
    runTo(3400) // GREEN and the grace period: allowed
    expect((await server.stop()).result).toMatchObject({ reason: "stopped" })
    await server.reset()

    await server.start()
    runTo(3300)
    server.driveLane("zone", { moving: true })
    run(500) // crosses into RED at 3500 while moving
    expect((await server.stop()).result).toMatchObject({ reason: "violation" })
  })

  it("freezing (still) never violates and the host can confirm the finish in GREEN", async () => {
    const { server, runTo } = setup()
    await server.start()
    runTo(1500)
    const snapshot = await server.finish()
    expect(snapshot.result).toMatchObject({ reason: "winner", winnerId: "1" })
    expect(snapshot.players[0].status).toBe("finished")
  })

  it("an unknown source aborts the round with source_unavailable", async () => {
    const { server, events, run } = setup({ config: { ...FAST, unknownAbortMs: 3000 } })
    await ready(events)
    await server.selectSource("mock", { scenarioId: "unknown" })
    await server.start()
    run(5000)
    expect((await server.stop()).result).toMatchObject({
      reason: "source_unavailable",
      finishedAtSessionMs: 4000,
    })
  })

  it("a still mock keeps the round alive past the source timeout", async () => {
    const { server, run } = setup({ config: { ...FAST, unknownAbortMs: 1500 } })
    await server.selectSource("mock", { scenarioId: "still" })
    await server.start()
    run(3400)
    expect((await server.stop()).result).toMatchObject({ reason: "stopped" })
  })
})

describe("mode A", () => {
  async function startA(setupResult: ReturnType<typeof setup>) {
    const { server } = setupResult
    await server.setConfig({ ...(await server.getConfig()), gameMode: "A", playerCount: 2 })
    return server.start()
  }

  it("binds the mock identity mapping and eliminates only the violator", async () => {
    const ctx = setup()
    const started = await startA(ctx)
    expect(started.players.map((p) => p.trackId)).toEqual(["track-1", "track-2"])
    ctx.runTo(3400)
    ctx.server.driveLane("track-2", { moving: true })
    ctx.run(300) // into RED
    const players = (await ctx.server.stop()).players
    expect(players.map((p) => p.status)).toEqual(["active", "eliminated"])
  })

  it("the first player to run into the finish zone during GREEN wins", async () => {
    // A long GREEN: running the 7 m to the finish line takes about 5 s at 1.4 m/s.
    const ctx = setup({ config: { ...FAST, greenMinMs: 20_000, greenMaxMs: 20_000 } })
    await startA(ctx)
    ctx.runTo(1100)
    ctx.server.driveLane("track-1", { moving: true })
    ctx.run(3000)
    const midway = (await ctx.server.getDevice(), ctx.server["snapshot"]())
    expect(midway.result).toBeNull()
    expect(midway.players[0].position?.y).toBeGreaterThan(2)
    expect(midway.players[0].zoneId).toBe("playfield")
    ctx.run(4000)
    const snapshot = await ctx.server.stop()
    expect(snapshot.result).toMatchObject({ reason: "winner", winnerId: "1" })
    expect(snapshot.players[0]).toMatchObject({ status: "finished", zoneId: "finish" })
    expect(snapshot.players[0].position?.y).toBeGreaterThanOrEqual(7)
    expect(snapshot.players[1]).toMatchObject({ status: "active", position: { y: 0 } })
  })

  it("nobody walks during the countdown; a button held into GREEN starts walking then", async () => {
    const ctx = setup({ config: { ...FAST, greenMinMs: 20_000, greenMaxMs: 20_000 } })
    await startA(ctx)
    ctx.runTo(100) // countdown (0..1000)
    ctx.server.driveLane("track-1", { moving: true })
    ctx.runTo(950)
    const lab = ctx.server.lab.summary().links.find((l) => l.id === "track-1")
    expect(lab).toMatchObject({ y: 0, moving: false }) // the radio channel sees nobody walking
    ctx.runTo(2500) // GREEN, still holding
    expect(ctx.server.lab.summary().links.find((l) => l.id === "track-1")?.y).toBeGreaterThan(1)
  })

  it("once someone has won, the other player can no longer walk", async () => {
    const ctx = setup({ config: { ...FAST, greenMinMs: 20_000, greenMaxMs: 20_000 } })
    await startA(ctx)
    ctx.runTo(1100)
    ctx.server.driveLane("track-1", { moving: true })
    ctx.run(7000)
    expect(ctx.server["snapshot"]().result).toMatchObject({ reason: "winner", winnerId: "1" })
    ctx.server.driveLane("track-2", { moving: true })
    ctx.run(2000)
    const other = ctx.server.lab.summary().links.find((l) => l.id === "track-2")
    expect(other).toMatchObject({ y: 0, moving: false })
  })

  it("an eliminated player stops dead and ignores the controls until the next round", async () => {
    const ctx = setup()
    await startA(ctx)
    ctx.runTo(3400)
    ctx.server.driveLane("track-2", { moving: true })
    ctx.run(400) // into RED: player 2 is caught
    const caught = ctx.server["snapshot"]()
    expect(caught.players[1].status).toBe("eliminated")
    const stoppedAt = caught.players[1].position?.y ?? 0
    ctx.server.driveLane("track-2", { moving: true }) // trying to keep walking
    ctx.run(1500)
    expect(ctx.server["snapshot"]().players[1].position?.y).toBeCloseTo(stoppedAt, 5)
    expect(ctx.server.lab.isLocked("track-2")).toBe(true)
    expect(ctx.server.lab.isLocked("track-1")).toBe(false)
  })

  it("a player who reached the finish cannot walk back, and a reset frees everybody", async () => {
    const ctx = setup({ config: { ...FAST, greenMinMs: 20_000, greenMaxMs: 20_000 } })
    await startA(ctx)
    ctx.runTo(1100)
    ctx.server.driveLane("track-1", { moving: true })
    ctx.run(7000)
    const done = ctx.server["snapshot"]()
    expect(done.players[0].status).toBe("finished")
    const finishedAt = done.players[0].position?.y ?? 0
    expect(finishedAt).toBeGreaterThanOrEqual(7)
    ctx.run(3000) // still holding: it must not bounce back
    expect(ctx.server["snapshot"]().players[0].position?.y).toBeCloseTo(finishedAt, 5)
    await ctx.server.reset()
    ctx.run(100) // the next scheduler step releases everybody
    expect(ctx.server.lab.isLocked("track-1")).toBe(false)
  })

  it("only mode A reports positions; the zone observation of build B has none", async () => {
    const b = setup()
    await b.server.start()
    b.run(1500)
    b.server.driveLane("zone", { moving: true })
    b.run(1500)
    expect((await b.server.stop()).players[0].position).toBeNull()
  })

  it("rejects host-confirmed finish and a roster that does not fit the mode", async () => {
    const ctx = setup()
    await startA(ctx)
    ctx.runTo(1500)
    await expectApiError(ctx.server.finish(), 409, "UNSUPPORTED_OPERATION")
    await ctx.server.reset()
    await expectApiError(ctx.server.start(["only-one"]), 400, "INVALID_ROSTER")
  })
})

describe("the synthetic radio channel (CSI) source", () => {
  it("must be calibrated on an empty room before a round can start", async () => {
    const { server, events, run } = setup({ calibrationMs: 1500 })
    await ready(events)
    const first = events[0] as Extract<ServerEvent, { type: "system.snapshot" }>
    expect(first.data.source.state).toBe("calibrating")
    expect(first.data.source.capabilities.rawCsi).toBe(true)
    await expectApiError(server.start(), 409, "SOURCE_NOT_READY")

    run(1800)
    const updates = events.filter((e) => e.type === "source.updated")
    expect(updates.at(-1)?.data).toMatchObject({ state: "ready", sourceId: "csi-sim-1" })
    expect((await server.start()).phase).toBe("countdown")
  })

  it("keeps its calibration when the visitor switches sources and back", async () => {
    const { server, events } = setup({ calibrationMs: 0 })
    await ready(events)
    await server.selectSource("mock", { scenarioId: "still" })
    const back = await server.selectSource("mock", { scenarioId: "interactive" })
    expect(back.state).toBe("ready")
  })

  it("the radio channel reacts even outside a round", async () => {
    const { server, run } = setup()
    server.driveLane("zone", { moving: true })
    run(800)
    expect(server.lab.summary().links[0].state).toBe("move")
    server.driveLane("zone", { moving: false })
    run(1200)
    expect(server.lab.summary().links[0].state).toBe("still")
  })

  it("moderate interference only makes the detector say UNKNOWN: nobody is punished", async () => {
    const { server, run, runTo } = setup({ config: { ...FAST, unknownAbortMs: 30_000 } })
    server.setInterference(1)
    await server.start()
    runTo(5000) // through GREEN, grace and RED, standing perfectly still
    expect(server.lab.summary().links[0].state).toBe("unknown")
    const snapshot = await server.stop()
    expect(snapshot.result).toMatchObject({ reason: "stopped" })
    expect(run).toBeDefined()
  })

  it("strong interference causes a false alarm: a still player is flagged on RED", async () => {
    const { server, runTo } = setup()
    server.setInterference(2)
    await server.start()
    runTo(4200)
    expect((await server.stop()).result).toMatchObject({ reason: "violation" })
  })

  it("detection lags: letting go just before RED can still be caught, the grace period exists for it", async () => {
    const lagging = setup({ config: { ...FAST, redGraceMs: 0 } }) // RED right at 3000
    await lagging.server.start()
    lagging.runTo(2000)
    lagging.server.driveLane("zone", { moving: true })
    lagging.runTo(2950)
    lagging.server.driveLane("zone", { moving: false }) // let go 50 ms before RED
    lagging.run(400)
    expect((await lagging.server.stop()).result).toMatchObject({ reason: "violation" })

    const forgiving = setup({ config: { ...FAST, redGraceMs: 1000 } }) // grace until 4000
    await forgiving.server.start()
    forgiving.runTo(2000)
    forgiving.server.driveLane("zone", { moving: true })
    forgiving.runTo(2950)
    forgiving.server.driveLane("zone", { moving: false })
    forgiving.run(2000) // the whole grace period and some RED, standing still
    expect((await forgiving.server.stop()).result).toMatchObject({ reason: "stopped" })
  })
})

describe("replay of the shipped scenarios", () => {
  const scenarios = bundledScenarios()

  it("bundles the scenarios from simulation/scenarios", () => {
    expect(scenarios.map((s) => s.manifest.scenarioId)).toEqual(
      expect.arrayContaining([
        "b-red-violation",
        "a-finish-win",
        "a-violation-then-finish",
        "a-walk-to-finish",
      ]),
    )
  })

  it.each(scenarios.map((s) => [s.manifest.scenarioId, s] as const))(
    "%s reproduces its expected result",
    async (_id, scenario) => {
      const expected = (
        scenario.manifest as { expected?: { reason: string; winnerId: string | null } }
      ).expected
      expect(expected).toBeDefined()
      const { server, events, run } = setup()
      await ready(events)
      const status = await server.selectSource("replay", {
        datasetId: scenario.manifest.scenarioId,
      })
      expect(status.message).toContain("not CSI")
      const dataset = (await server.getDatasets()).find(
        (d) => d.datasetId === scenario.manifest.scenarioId,
      )
      await server.setConfig({
        ...(await server.getConfig()),
        gameMode: scenario.manifest.gameMode,
        ...(dataset?.recommendedConfig as Partial<GameConfig>),
        sourceMode: "replay",
      })
      await server.start()
      run(scenario.manifest.durationMs + 1500)
      const result = (await server.stop()).result
      expect({ reason: result?.reason, winnerId: result?.winnerId }).toEqual(expected)
    },
  )

  it("reaching the end of the recording during a round aborts it", async () => {
    const short: Scenario = {
      manifest: {
        scenarioId: "short",
        gameMode: "B",
        durationMs: 100,
        provenance: { kind: "scripted" },
      },
      records: [0, 50, 100].map((tMs) => ({
        tMs,
        scope: "zone" as const,
        motion: "still" as const,
        quality: "valid" as const,
      })),
    }
    const { server, events, run } = setup({ scenarios: [short] })
    await ready(events)
    await server.selectSource("replay", { datasetId: "short" })
    await server.start()
    run(500)
    expect((await server.stop()).result).toMatchObject({ reason: "source_unavailable" })
    const errorEvent = events.find((e) => e.type === "system.error")
    expect(errorEvent?.data).toMatchObject({ code: "SOURCE_UNAVAILABLE", recoverable: true })
    const lastSource = events.filter((e) => e.type === "source.updated").at(-1)
    expect(lastSource?.data).toMatchObject({ state: "error" })
  })

  it("a zone-only recording cannot serve mode A (no emulation)", async () => {
    const { server } = setup()
    await server.selectSource("replay", { datasetId: "b-red-violation" })
    await server.setConfig({
      ...(await server.getConfig()),
      sourceMode: "replay",
      gameMode: "A",
      playerCount: 2,
    })
    await expectApiError(server.start(), 409, "UNSUPPORTED_CAPABILITY")
  })
})

describe("api semantics", () => {
  it("repeated start is 409, stop/reset are safe to repeat, finish needs GREEN", async () => {
    const { server } = setup()
    await server.stop() // IDLE: safe
    await server.start()
    await expectApiError(server.start(), 409, "INVALID_PHASE")
    await expectApiError(server.finish(), 409, "INVALID_PHASE") // COUNTDOWN
    expect((await server.stop()).result).toMatchObject({ reason: "stopped" })
    expect((await server.stop()).result).toMatchObject({ reason: "stopped" })
    expect((await server.reset()).phase).toBe("idle")
    expect((await server.reset()).phase).toBe("idle")
  })

  it("validates config, mode changes and source selection", async () => {
    const { server } = setup()
    const config = await server.getConfig()
    await expectApiError(
      server.setConfig({ ...config, greenMinMs: 9000, greenMaxMs: 1000 }),
      422,
      "VALIDATION_ERROR",
    )
    await expectApiError(
      server.setConfig({ ...config, sourceMode: "replay" }),
      400,
      "SOURCE_MODE_MISMATCH",
    )
    await expectApiError(
      server.selectSource("mock", { scenarioId: "nope" }),
      404,
      "UNKNOWN_SCENARIO",
    )
    await expectApiError(server.selectSource("replay"), 400, "DATASET_REQUIRED")
    await expectApiError(
      server.selectSource("replay", { datasetId: "../x" }),
      404,
      "UNKNOWN_DATASET",
    )
    await expectApiError(server.selectSource("physical"), 409, "UNSUPPORTED_SOURCE")
    await server.start()
    await expectApiError(server.setConfig(config), 409, "INVALID_PHASE")
    await expectApiError(server.selectSource("mock"), 409, "INVALID_PHASE")
  })

  it("a failed source selection keeps the previous source", async () => {
    const { server, events } = setup()
    await ready(events)
    await server.selectSource("mock", { scenarioId: "move" })
    await expectApiError(
      server.selectSource("replay", { datasetId: "nope" }),
      404,
      "UNKNOWN_DATASET",
    )
    const last = events.filter((e) => e.type === "source.updated").at(-1)
    expect(last?.data).toMatchObject({ mode: "mock", message: "mock scenario: move" })
  })

  it("the source mode is part of the effective config after selecting a source", async () => {
    const { server } = setup()
    await server.selectSource("replay", { datasetId: "b-red-violation" })
    expect((await server.getConfig()).sourceMode).toBe("replay")
  })
})

describe("virtual controller", () => {
  it("is unused in mode B and follows the game in mode A, with link loss and recovery", async () => {
    const ctx = setup()
    const { server, events } = ctx
    await ready(events)
    await server.start() // B
    ctx.runTo(1500)
    expect(events.some((e) => e.type === "device.updated" && e.data.display !== null)).toBe(false)
    await server.reset()

    await server.setConfig({ ...(await server.getConfig()), gameMode: "A", playerCount: 2 })
    await server.start()
    ctx.runTo(1100)
    const device = () => events.filter((e) => e.type === "device.updated").at(-1)?.data
    expect(device()).toMatchObject({
      connected: true,
      display: { light: "green", phase: "green", soundCue: "green" },
    })

    const lost = await server.setVirtualLink(false)
    expect(lost).toMatchObject({ connected: false, errorCode: "LINK_DOWN" })
    expect(lost.display).toMatchObject({ light: "off", soundCue: "none" })
    ctx.runTo(3600) // the game goes on while the device is away
    expect((await server.getDevice()).connected).toBe(false)

    const back = await server.setVirtualLink(true)
    expect(back).toMatchObject({ connected: true, errorCode: null })
    expect(back.display).toMatchObject({ light: "red", phase: "red", soundCue: "none" }) // latest, silent
  })

  it("each phase sounds once and a violation in A beeps without ending the round", async () => {
    const ctx = setup()
    const { server, events } = ctx
    await ready(events)
    await server.setConfig({ ...(await server.getConfig()), gameMode: "A", playerCount: 2 })
    await server.start()
    ctx.runTo(3400)
    server.driveLane("track-1", { moving: true })
    ctx.run(400)
    const cues = events
      .filter((e) => e.type === "device.updated")
      .map((e) => (e.data as { display: { soundCue: string } | null }).display?.soundCue)
      .filter((cue) => cue && cue !== "none")
    expect(cues).toEqual(["green", "red", "violation"])
  })
})
