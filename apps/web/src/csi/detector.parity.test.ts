/// <reference types="node" />
import { writeFileSync } from "node:fs"
import { describe, expect, it } from "vitest"
import { N_SUB } from "./constants"
import { Calibrator, MotionDetector, classify } from "./detector"

/**
 * The Python port (`rlgl_core.detection`) must behave exactly like this detector. Both are checked
 * against one fixture: `simulation/csi/detector-parity.json` (input frames + the scores this
 * implementation produced). Regenerate it only when the detector's behaviour is changed on purpose:
 *
 *   RLGL_WRITE_PARITY=1 npx vitest run src/csi/detector.parity.test.ts
 */

interface Fixture {
  calibration: number[][]
  frames: number[][]
  noiseVariance: number
  scores: number[]
  states: string[]
}

const fixtures = import.meta.glob<Fixture>("../../../../simulation/csi/detector-parity.json", {
  eager: true,
  import: "default",
})
const FIXTURE_PATH = "../../../../simulation/csi/detector-parity.json"

/** Deterministic pseudo noise in [-1, 1): the same on every machine, no PRNG state. */
function noise(i: number, k: number): number {
  const x = Math.sin(i * 12.9898 + k * 78.233) * 43758.5453
  return (x - Math.floor(x)) * 2 - 1
}

function frame(i: number, amplitude: number, motion: number): number[] {
  const row: number[] = []
  for (let k = 0; k < N_SUB; k++) {
    const base = 1 + 0.3 * Math.sin(0.4 * k)
    const moving = motion * Math.sin(0.5 * i + 0.3 * k)
    row.push(Math.round((base + amplitude * noise(i, k) + moving) * 1e4) / 1e4)
  }
  return row
}

function build(): Fixture {
  const calibration = Array.from({ length: 60 }, (_, i) => frame(i, 0.015, 0))
  const frames = [
    ...Array.from({ length: 60 }, (_, i) => frame(100 + i, 0.015, 0)), // still
    ...Array.from({ length: 60 }, (_, i) => frame(200 + i, 0.015, 0.3)), // clear motion
    ...Array.from({ length: 40 }, (_, i) => frame(300 + i, 0.06, 0)), // in between
  ]
  const calibrator = new Calibrator()
  for (const row of calibration) calibrator.add(Float32Array.from(row))
  const { noiseVariance } = calibrator.finish()
  const detector = new MotionDetector()
  detector.setNoiseVariance(noiseVariance)
  const scores: number[] = []
  const states: string[] = []
  for (const row of frames) {
    detector.push(Float32Array.from(row))
    const score = detector.score()
    scores.push(score)
    states.push(classify(score))
  }
  return { calibration, frames, noiseVariance, scores, states }
}

describe("detector parity fixture", () => {
  it.skipIf(!process.env.RLGL_WRITE_PARITY)("writes the fixture", () => {
    const text = JSON.stringify(build()) + "\n"
    writeFileSync(new URL(FIXTURE_PATH, import.meta.url), text)
  })

  it("reproduces the committed scores", () => {
    const committed = Object.values(fixtures)[0]
    expect(committed, "fixture missing").toBeDefined()
    const rebuilt = build()
    expect(rebuilt.states).toEqual(committed.states)
    expect(rebuilt.noiseVariance).toBeCloseTo(committed.noiseVariance, 9)
    rebuilt.scores.forEach((score, i) => {
      expect(score).toBeCloseTo(committed.scores[i], 6)
    })
    // The fixture exercises all three outcomes, otherwise it proves little.
    expect(new Set(committed.states)).toEqual(new Set(["still", "move", "unknown"]))
  })
})
