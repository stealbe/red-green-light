export type Rng = () => number

/**
 * Small seeded PRNG (mulberry32) returning floats in [0, 1).
 *
 * The Python reference engine uses a Mersenne Twister, so random schedules are intentionally NOT
 * identical across the two implementations; conformance traces use fixed (min == max) durations.
 */
export function createRng(seed: number | null): Rng {
  let state = (seed ?? Math.floor(Math.random() * 2 ** 32)) >>> 0
  return () => {
    state = (state + 0x6d2b79f5) >>> 0
    let t = state
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/** Integer in [min, max] (inclusive), like Python's ``randint``. */
export function randomDuration(rng: Rng, minMs: number, maxMs: number): number {
  return minMs + Math.floor(rng() * (maxMs - minMs + 1))
}
