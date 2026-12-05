import { N_SUB, T_MOVE, T_STILL, WINDOW } from "./constants"

export type DetectorState = "still" | "move" | "unknown"

/** Collects an empty-room recording and turns it into a baseline (mean amplitude, noise floor). */
export class Calibrator {
  private readonly sum = new Float64Array(N_SUB)
  private readonly sumSq = new Float64Array(N_SUB)
  private samples = 0

  add(frame: Float32Array): void {
    for (let k = 0; k < N_SUB; k++) {
      this.sum[k] += frame[k]
      this.sumSq[k] += frame[k] * frame[k]
    }
    this.samples += 1
  }

  get count(): number {
    return this.samples
  }

  finish(): { mean: Float32Array; noiseVariance: number } {
    const mean = new Float32Array(N_SUB)
    let variance = 0
    for (let k = 0; k < N_SUB; k++) {
      const m = this.sum[k] / this.samples
      mean[k] = m
      variance += Math.max(this.sumSq[k] / this.samples - m * m, 0)
    }
    return { mean, noiseVariance: Math.max(variance / N_SUB, 1e-12) }
  }
}

/** Explainable motion detector: variance of CSI amplitudes over a short window vs. the noise floor. */
export class MotionDetector {
  private readonly ring = new Float32Array(WINDOW * N_SUB)
  private head = 0
  private filled = 0
  private noiseVariance = 1

  setNoiseVariance(value: number): void {
    this.noiseVariance = value
  }

  push(frame: Float32Array): void {
    this.ring.set(frame, this.head * N_SUB)
    this.head = (this.head + 1) % WINDOW
    this.filled = Math.min(this.filled + 1, WINDOW)
  }

  get ready(): boolean {
    return this.filled >= WINDOW
  }

  /** Mean per-subcarrier amplitude variance over the window, relative to the empty-room noise. */
  score(): number {
    if (this.filled < 2) return 0
    const n = this.filled
    let total = 0
    for (let k = 0; k < N_SUB; k++) {
      let mean = 0
      for (let i = 0; i < n; i++) mean += this.ring[i * N_SUB + k]
      mean /= n
      let variance = 0
      for (let i = 0; i < n; i++) {
        const d = this.ring[i * N_SUB + k] - mean
        variance += d * d
      }
      total += variance / (n - 1)
    }
    return total / N_SUB / this.noiseVariance
  }
}

export function classify(score: number): DetectorState {
  if (score >= T_MOVE) return "move"
  if (score <= T_STILL) return "still"
  return "unknown" // neither clearly moving nor clearly still: do not guess
}
