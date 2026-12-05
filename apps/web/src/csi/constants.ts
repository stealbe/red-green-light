import { SCENE } from "@/features/game/scene"

/** Wi-Fi 20 MHz (HT20): 52 data subcarriers, indices -26..-1 and 1..26. */
export const N_SUB = 52
export const SUBCARRIER_SPACING_HZ = 312_500
/** Channel 6 (2.4 GHz), a typical ESP32 / router band. */
export const CARRIER_HZ = 2_437_000_000
export const LIGHT_SPEED = 299_792_458

/** One synthetic channel measurement every 10 ms. */
export const SAMPLE_RATE_HZ = 100
export const STEP_MS = 1000 / SAMPLE_RATE_HZ
/** Features are computed over the last 0.4 s and refreshed 10 times a second. */
export const WINDOW = 40
export const DECISION_EVERY = 10
/** Six seconds of history for the waterfall. */
export const COLS = 600

export const CALIBRATION_MS = 1500
export const NOISE_SIGMA = 0.015
export const PERSON_AMPLITUDE = 0.3
export const WALK_SPEED_MS = 1.4
/**
 * Chest/sway micro-motion of a still person: ±1.5 mm of path length at 0.3 Hz. Real breathing
 * is larger, but at ±4 mm it painted slow coherent blocks on the waterfall that read as activity.
 */
export const BREATH_AMPLITUDE_M = 0.0015
export const BREATH_HZ = 0.3

/**
 * Score = mean per-subcarrier amplitude variance over the window / the empty-room variance.
 * An empty room scores ~1. The band between the two lines is "unknown".
 */
export const T_STILL = 5
export const T_MOVE = 20

/** Interference level 0..3 multiplies the noise: x1, x3, x5, x7. */
export const INTERFERENCE_FACTORS = [1, 3, 5, 7] as const

/** The router (TX) and the receiver (RX) sit at the finish end, left and right of the field. */
export const RADIO = {
  tx: { x: -0.7, y: SCENE.lengthM + 0.4 },
  rx: { x: SCENE.widthM + 0.7, y: SCENE.lengthM + 0.4 },
} as const

/** Lane IDs the lab simulates: the whole zone (build B) and up to four tracked players (A). */
export const LANE_IDS = ["zone", "track-1", "track-2", "track-3", "track-4"] as const
