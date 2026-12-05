import { describe, expect, it } from "vitest"
import type { GameConfig } from "@/types/contracts"
import { ManualClock } from "./clock"
import { GameEngine } from "./engine"
import { EngineError, type DomainEvent, type EngineObservation, type EngineState } from "./types"

// Golden traces are produced by the Python reference engine (core/tools/export_golden.py).
type Step =
  | { op: "start"; roster: string[] | null; sessionId: string }
  | { op: "bind"; playerId: string; trackId: string }
  | { op: "advance"; ms: number }
  | { op: "wait"; ms: number }
  | { op: "observe"; observations: EngineObservation[] }
  | { op: "finish" }
  | { op: "stop" }
  | { op: "reset" }
  | { op: "configure"; config: GameConfig }

interface Entry {
  step: Step
  expect: { error: string | null; events: DomainEvent[]; state: EngineState }
}

interface Trace {
  name: string
  description: string
  clockStartMs: number
  initialSessionId: string
  config: GameConfig
  steps: Entry[]
}

const traces = Object.values(
  import.meta.glob<Trace>("../../../../simulation/golden/*.json", {
    eager: true,
    import: "default",
  }),
)

function apply(engine: GameEngine, clock: ManualClock, step: Step): DomainEvent[] {
  switch (step.op) {
    case "start":
      return engine.start(step.roster, step.sessionId)
    case "bind":
      return engine.bindTrack(step.playerId, step.trackId)
    case "advance":
      clock.advance(step.ms)
      return engine.tick()
    case "wait":
      clock.advance(step.ms) // time passes, nobody ticks
      return []
    case "observe":
      return engine.processObservations(step.observations)
    case "finish":
      return engine.confirmFinish()
    case "stop":
      return engine.stop()
    case "reset":
      return engine.reset()
    case "configure":
      engine.configure(step.config)
      return []
  }
}

describe("golden traces from the Python reference engine", () => {
  it("are present (the generator has been run)", () => {
    expect(traces.length).toBeGreaterThanOrEqual(25)
  })

  describe.each(traces.map((trace) => [trace.name, trace] as const))("%s", (_name, trace) => {
    it("reproduces every step: events, errors and state", () => {
      const clock = new ManualClock(trace.clockStartMs)
      const engine = new GameEngine(trace.initialSessionId, trace.config, clock)

      trace.steps.forEach((entry, index) => {
        const where = `${trace.name} step ${index} (${JSON.stringify(entry.step).slice(0, 120)})`
        let events: DomainEvent[] = []
        let error: string | null = null
        try {
          events = apply(engine, clock, entry.step)
        } catch (caught) {
          if (!(caught instanceof EngineError)) throw caught
          error = caught.code
        }
        expect(error, `${where}: error`).toBe(entry.expect.error)
        expect(events, `${where}: events`).toEqual(entry.expect.events)
        expect(engine.getState(), `${where}: state`).toEqual(entry.expect.state)
      })
    })
  })
})
