import { createRng, type Rng } from "@/engine/rng"
import { CARRIER_HZ, LIGHT_SPEED, N_SUB, SUBCARRIER_SPACING_HZ } from "./constants"
import { STATIC_PATHS, TORSO_HEIGHT, personPath } from "./room"

/**
 * Illustrative synthetic CSI: the room's multipath channel plus one reflection off a person.
 *
 *   H_k(t) = sum_i a_i e^{-j 2 pi (fc + f_k) L_i / c}              (direct path + 6 reflections)
 *          + A e^{-j 2 pi (fc + f_k) L(t) / c}                     (reflection off the person)
 *          + noise
 *
 * The static paths come from the room geometry (image method, see room.ts); L(t) is the
 * TX -> person -> RX path length. A walking person changes L by up to ~2.5 m/s, which spins the
 * phase at a Doppler frequency of ~20 Hz and makes the amplitude |H_k| swing; a still person
 * only perturbs it by their breathing. This is a teaching model of how CSI sensing works in
 * principle, not a propagation simulator and not measured data.
 */

/** Subcarrier frequency offsets from the carrier, in Hz (the DC subcarrier is not used). */
export const SUBCARRIER_OFFSETS_HZ: readonly number[] = (() => {
  const offsets: number[] = []
  for (let index = -26; index <= 26; index++) {
    if (index !== 0) offsets.push(index * SUBCARRIER_SPACING_HZ)
  }
  return offsets
})()

export interface StaticChannel {
  re: Float64Array
  im: Float64Array
}

/**
 * The empty room's channel, from the room geometry. Reflection strengths are perturbed by up to
 * ±10 % per link (reproducibly from `seed`) so that different links look a little different.
 */
export function makeStaticChannel(seed: number): StaticChannel {
  const rng = createRng(seed)
  const re = new Float64Array(N_SUB)
  const im = new Float64Array(N_SUB)
  for (const path of STATIC_PATHS) {
    const amplitude = path.amplitude * (path.kind === "los" ? 1 : 0.9 + 0.2 * rng())
    for (let k = 0; k < N_SUB; k++) {
      const cycles = ((CARRIER_HZ + SUBCARRIER_OFFSETS_HZ[k]) * path.length) / LIGHT_SPEED
      const angle = -2 * Math.PI * (cycles % 1)
      re[k] += amplitude * Math.cos(angle)
      im[k] += amplitude * Math.sin(angle)
    }
  }
  return { re, im }
}

export interface Point {
  x: number
  y: number
}

/** TX -> person -> RX path length in metres (the person reflects at torso height). */
export function pathLength(person: Point): number {
  return personPath(person, 0).length
}

export { TORSO_HEIGHT }

/** Standard normal sample (Box-Muller). */
function gaussian(rng: Rng): number {
  const u = Math.max(rng(), 1e-12)
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * rng())
}

export interface Reflector {
  /** Reflected path length TX -> person -> RX, metres. */
  length: number
  amplitude: number
}

/** Fill `out` with the amplitude |H_k| of one channel measurement. */
export function measureAmplitudes(
  room: StaticChannel,
  reflectors: readonly Reflector[],
  noiseSigma: number,
  rng: Rng,
  out: Float32Array,
): void {
  for (let k = 0; k < N_SUB; k++) {
    let re = room.re[k]
    let im = room.im[k]
    for (const reflector of reflectors) {
      const cycles = ((CARRIER_HZ + SUBCARRIER_OFFSETS_HZ[k]) * reflector.length) / LIGHT_SPEED
      const angle = -2 * Math.PI * (cycles % 1)
      re += reflector.amplitude * Math.cos(angle)
      im += reflector.amplitude * Math.sin(angle)
    }
    re += noiseSigma * gaussian(rng)
    im += noiseSigma * gaussian(rng)
    out[k] = Math.hypot(re, im)
  }
}
