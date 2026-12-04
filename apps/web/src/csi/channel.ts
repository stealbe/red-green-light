import { createRng, type Rng } from "@/engine/rng"
import { CARRIER_HZ, LIGHT_SPEED, N_SUB, RADIO, SUBCARRIER_SPACING_HZ } from "./constants"

/**
 * Illustrative synthetic CSI: a static multipath channel plus one reflection off a person.
 *
 *   H_k(t) = sum_i a_i e^{j(phi_i - 2 pi f_k tau_i)}               (static room)
 *          + A e^{-j 2 pi (fc + f_k) L(t) / c}                     (reflection off the person)
 *          + noise
 *
 * L(t) is the TX -> person -> RX path length. A walking person changes L by up to ~2.5 m/s,
 * which spins the phase at a Doppler frequency of ~20 Hz and makes the amplitude |H_k| swing;
 * a still person only perturbs it by their breathing. This is a teaching model of how CSI
 * sensing works in principle, not a propagation simulator and not measured data.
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

/** A random but reproducible multipath room (four paths, delays of tens of nanoseconds). */
export function makeStaticChannel(seed: number): StaticChannel {
  const rng = createRng(seed)
  const re = new Float64Array(N_SUB)
  const im = new Float64Array(N_SUB)
  const gains = [1.0, 0.6, 0.38, 0.22]
  const delaysNs = [18, 52, 93, 140]
  gains.forEach((gain, path) => {
    const amplitude = gain * (0.8 + 0.4 * rng())
    const delay = (delaysNs[path] + 8 * rng()) * 1e-9
    const phase = 2 * Math.PI * rng()
    for (let k = 0; k < N_SUB; k++) {
      const angle = phase - 2 * Math.PI * SUBCARRIER_OFFSETS_HZ[k] * delay
      re[k] += amplitude * Math.cos(angle)
      im[k] += amplitude * Math.sin(angle)
    }
  })
  return { re, im }
}

export interface Point {
  x: number
  y: number
}

/** TX -> person -> RX path length in metres. */
export function pathLength(person: Point): number {
  const { tx, rx } = RADIO
  return Math.hypot(person.x - tx.x, person.y - tx.y) + Math.hypot(person.x - rx.x, person.y - rx.y)
}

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
