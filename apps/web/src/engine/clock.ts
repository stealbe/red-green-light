export interface Clock {
  nowMs(): number
}

/** Monotonic clock for live use (immune to wall-clock adjustments). */
export const monotonicClock: Clock = { nowMs: () => Math.floor(performance.now()) }

/** Deterministic clock for tests and conformance traces. */
export class ManualClock implements Clock {
  private current: number

  constructor(startMs = 0) {
    this.current = startMs
  }

  nowMs(): number {
    return this.current
  }

  advance(ms: number): void {
    if (ms < 0) throw new RangeError("Cannot advance the clock by a negative amount")
    this.current += ms
  }
}
