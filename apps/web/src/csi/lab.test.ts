import { describe, expect, it } from "vitest"
import { SCENE } from "@/features/game/scene"
import { CALIBRATION_MS, COLS, N_SUB, T_MOVE, T_STILL, WALK_SPEED_MS } from "./constants"
import { classify } from "./detector"
import { CsiLab, STATE_CALIBRATING, STATE_MOVE } from "./lab"

/** Run the lab for `ms` of simulated time (the lab has no timers of its own). */
function runFor(lab: CsiLab, from: number, ms: number): number {
  for (let t = from; t <= from + ms; t += 10) lab.advance(t)
  return from + ms
}

/** A ready lab (instant calibration) with its clock started. */
function readyLab(options: { seed?: number } = {}) {
  const lab = new CsiLab({ calibrationMs: 0, ...options })
  lab.advance(0)
  return lab
}

const only = (lab: CsiLab, id = "zone") => lab.summary().links.find((l) => l.id === id)!

describe("detector thresholds", () => {
  it("classify: still below the lower line, move above the upper, unknown in between", () => {
    expect(classify(T_STILL - 0.1)).toBe("still")
    expect(classify(T_STILL)).toBe("still")
    expect(classify((T_STILL + T_MOVE) / 2)).toBe("unknown")
    expect(classify(T_MOVE)).toBe("move")
    expect(classify(1000)).toBe("move")
  })
})

describe("calibration", () => {
  it("takes the configured time, reports progress and publishes a baseline", () => {
    const lab = new CsiLab({ calibrationMs: 1500 })
    lab.advance(0)
    expect(lab.ready).toBe(false)
    expect(lab.summary().calibrationProgress).toBe(0)
    runFor(lab, 0, 700)
    const half = lab.summary().calibrationProgress
    expect(half).toBeGreaterThan(0.3)
    expect(half).toBeLessThan(0.7)
    expect(only(lab).state).toBe("calibrating")
    runFor(lab, 700, 900)
    expect(lab.ready).toBe(true)
    expect(lab.summary().calibrationProgress).toBe(1)
    expect(lab.summary().noiseVariance).toBeGreaterThan(0)
  })

  it("can be instant (tests / reduced waiting)", () => {
    const lab = new CsiLab({ calibrationMs: 0 })
    expect(lab.ready).toBe(true)
    expect(lab.summary().calibrated).toBe(true)
  })

  it("marks calibration columns in the history", () => {
    const lab = new CsiLab({ calibrationMs: 1500 })
    lab.advance(0)
    runFor(lab, 0, 300)
    const view = lab.view("zone")!
    expect(view.stateHist[view.head - 1]).toBe(STATE_CALIBRATING)
  })
})

describe("detection", () => {
  it("a person standing still is STILL with a score near the empty-room noise", () => {
    const lab = readyLab()
    runFor(lab, 0, 1500)
    const zone = only(lab)
    expect(zone.state).toBe("still")
    expect(zone.score).toBeLessThan(T_STILL)
    expect(zone.score).toBeGreaterThan(0.2)
  })

  it("walking is MOVE quickly and STILL again within about half a second", () => {
    const lab = readyLab()
    let t = runFor(lab, 0, 1000)
    lab.setMoving("zone", true)
    t = runFor(lab, t, 400)
    expect(only(lab).state).toBe("move")
    expect(only(lab).score).toBeGreaterThan(T_MOVE)

    lab.setMoving("zone", false)
    t = runFor(lab, t, 200)
    expect(only(lab).state).not.toBe("still") // the window still holds motion: detection lags
    runFor(lab, t, 600)
    expect(only(lab).state).toBe("still")
  })

  it("with the receiver's link down nothing is measured: empty channel, UNKNOWN, no decisions", () => {
    const lab = readyLab()
    let t = runFor(lab, 0, 1000)
    lab.drainDecisions()
    lab.setMoving("zone", true)
    lab.setSignal(false)
    t = runFor(lab, t, 1000)
    expect(only(lab).state).toBe("unknown")
    expect(lab.drainDecisions()).toEqual([])
    const view = lab.view("zone")!
    let lit = 0
    for (let c = 1; c <= 50; c++) {
      const col = (view.head - c + COLS) % COLS
      for (let k = 0; k < N_SUB; k++) if (view.heat[col * N_SUB + k] !== 0) lit++
    }
    expect(lit).toBe(0) // no jitter at all in the last half second: there is no data
    expect(only(lab).y).toBeGreaterThan(0) // the person still walked
    lab.setSignal(true)
    runFor(lab, t, 400)
    expect(only(lab).state).toBe("move") // measured again
    expect(lab.drainDecisions().length).toBeGreaterThan(0)
  })

  it("moderate interference makes the detector admit it cannot tell (UNKNOWN)", () => {
    const lab = readyLab()
    lab.setInterference(1)
    runFor(lab, 0, 1500)
    expect(only(lab).state).toBe("unknown")
  })

  it("strong interference raises false alarms: a still person looks like MOVE", () => {
    const lab = readyLab()
    lab.setInterference(2)
    runFor(lab, 0, 1500)
    expect(only(lab).state).toBe("move")
    lab.setInterference(0)
    runFor(lab, 1500, 1000)
    expect(only(lab).state).toBe("still")
  })

  it("clamps the interference level", () => {
    const lab = readyLab()
    lab.setInterference(99)
    expect(lab.interferenceLevel).toBe(3)
    lab.setInterference(-5)
    expect(lab.interferenceLevel).toBe(0)
  })
})

describe("world and observations", () => {
  it("a walking person advances at the walking speed and turns around at the end", () => {
    const lab = readyLab()
    lab.setMoving("zone", true)
    runFor(lab, 0, 1000)
    expect(only(lab).y).toBeGreaterThan(WALK_SPEED_MS * 0.9)
    expect(only(lab).y).toBeLessThan(WALK_SPEED_MS * 1.1)
    runFor(lab, 1000, 20_000) // far longer than the field
    expect(only(lab).y).toBeGreaterThanOrEqual(0)
    expect(only(lab).y).toBeLessThanOrEqual(SCENE.lengthM)
  })

  it("emits ten decisions per second per lane with the person's position, then drains", () => {
    const lab = readyLab()
    runFor(lab, 0, 1000) // fill the window first
    lab.drainDecisions()
    runFor(lab, 1000, 1000)
    const decisions = lab.drainDecisions()
    expect(decisions.length).toBeGreaterThanOrEqual(9)
    expect(decisions.length).toBeLessThanOrEqual(11)
    expect(decisions.every((d) => d.laneId === "zone")).toBe(true)
    expect(lab.drainDecisions()).toEqual([])
    expect(decisions[0].x).toBe(SCENE.widthM / 2)
  })

  it("simulates one independent link per player in mode A", () => {
    const lab = readyLab()
    lab.setLanes(["track-1", "track-2"])
    lab.begin()
    runFor(lab, 0, 1200)
    lab.setMoving("track-1", true)
    runFor(lab, 1200, 600)
    const links = lab.summary().links
    expect(links.map((l) => l.id)).toEqual(["track-1", "track-2"])
    expect(links.find((l) => l.id === "track-1")!.state).toBe("move")
    expect(links.find((l) => l.id === "track-2")!.state).toBe("still")
    expect(links[0].x).toBe(1.5)
    expect(links[1].x).toBe(4.5)
  })

  it("begin() puts everybody back on the start line, standing still", () => {
    const lab = readyLab()
    lab.setMoving("zone", true)
    runFor(lab, 0, 1500)
    expect(only(lab).y).toBeGreaterThan(1)
    lab.begin()
    expect(only(lab)).toMatchObject({ y: 0, moving: false })
    expect(lab.drainDecisions()).toEqual([])
  })

  it("a locked person stands still, ignores the controls, and begin() releases them", () => {
    const lab = readyLab()
    // The snapshot is refreshed ten times a second: force a refresh before reading it.
    const fresh = () => {
      lab.setInterference(lab.interferenceLevel)
      return only(lab)
    }
    lab.setMoving("zone", true)
    runFor(lab, 0, 1000)
    const stoppedAt = fresh().y
    expect(stoppedAt).toBeGreaterThan(0.5)
    lab.lock("zone")
    expect(lab.isLocked("zone")).toBe(true)
    lab.setMoving("zone", true)
    runFor(lab, 1000, 1000)
    expect(fresh()).toMatchObject({ y: stoppedAt, moving: false })
    lab.begin()
    expect(lab.isLocked("zone")).toBe(false)
    lab.setMoving("zone", true)
    runFor(lab, 2000, 200)
    expect(fresh().moving).toBe(true)
  })

  it("finishes calibrating on time even if the page stalls for seconds meanwhile", () => {
    const lab = new CsiLab({ calibrationMs: CALIBRATION_MS }) // the real calibration length
    lab.advance(0)
    expect(lab.ready).toBe(false)
    lab.advance(CALIBRATION_MS + 3000) // one late tick after a long stall (first 3D frames, a busy CPU)
    expect(lab.ready).toBe(true)
  })

  it("does not replay minutes of samples after a long pause", () => {
    const lab = readyLab()
    lab.setMoving("zone", true)
    lab.advance(10)
    lab.advance(10 + 10 * 60_000) // a tab that slept for ten minutes
    expect(only(lab).y).toBeLessThan(WALK_SPEED_MS * 0.4) // at most 250 ms of walking
  })
})

describe("history for the canvas views", () => {
  it("records deviations near zero when still and large swings when moving", () => {
    const lab = readyLab()
    runFor(lab, 0, 1000)
    const quiet = lab.view("zone")!
    const quietSwing = Math.max(...quiet.heat.slice(0, quiet.written * 52).map(Math.abs))
    lab.setMoving("zone", true)
    runFor(lab, 1000, 600)
    const view = lab.view("zone")!
    const colSum = (col: number) => {
      let s = 0
      for (let k = 0; k < 52; k++) s += Math.abs(view.heat[col * 52 + k])
      return s / 52
    }
    const sumQuiet = colSum(40)
    const sumMoving = colSum(view.head - 1)
    expect(quietSwing).toBeLessThanOrEqual(1)
    expect(sumQuiet).toBeLessThan(0.35) // only noise: a standing person is part of the background
    expect(sumMoving).toBeGreaterThan(0.6)
    expect(sumMoving).toBeGreaterThan(sumQuiet * 2.5)
    expect(view.stateHist[view.head - 1]).toBe(STATE_MOVE)
  })

  it("records the game phase per column", () => {
    const lab = readyLab()
    lab.setPhase(2)
    runFor(lab, 0, 200)
    lab.setPhase(4)
    runFor(lab, 200, 200)
    const view = lab.view("zone")!
    expect(view.phaseHist[view.head - 1]).toBe(4)
    expect(view.phaseHist[view.head - 30]).toBe(2)
  })

  it("never writes beyond the ring: it wraps and keeps the newest columns", () => {
    const lab = readyLab()
    runFor(lab, 0, 9000) // 900 samples > 600 columns
    const view = lab.view("zone")!
    expect(view.written).toBe(600)
    expect(view.head).toBeGreaterThanOrEqual(0)
    expect(view.head).toBeLessThan(600)
  })
})

describe("determinism and notification", () => {
  it("the same seed gives the same decisions", () => {
    const run = () => {
      const lab = readyLab({ seed: 42 })
      lab.setMoving("zone", true)
      runFor(lab, 0, 2000)
      return lab.drainDecisions().map((d) => [d.state, Math.round(d.score), d.y.toFixed(3)])
    }
    expect(run()).toEqual(run())
  })

  it("notifies subscribers about ten times a second and stops after unsubscribe", () => {
    const lab = readyLab()
    let calls = 0
    const off = lab.subscribe(() => (calls += 1))
    runFor(lab, 0, 1000)
    expect(calls).toBeGreaterThanOrEqual(8)
    off()
    const before = calls
    runFor(lab, 1000, 1000)
    expect(calls).toBe(before)
  })

  it("only simulates the active lanes after calibration", () => {
    const lab = readyLab()
    runFor(lab, 0, 500)
    const idle = lab.view("track-1")!
    const written = idle.written
    runFor(lab, 500, 500)
    expect(lab.view("track-1")!.written).toBe(written)
    expect(lab.view("zone")!.written).toBeGreaterThan(written)
  })
})
