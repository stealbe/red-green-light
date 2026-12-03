import type { GameConfig } from "@/types/contracts"

export type TimingKey =
  | "countdownMs"
  | "greenMinMs"
  | "greenMaxMs"
  | "redGraceMs"
  | "redMinMs"
  | "redMaxMs"
  | "roundTimeoutMs"
  | "unknownAbortMs"

export interface TimingField {
  key: TimingKey
  label: string
  /** Zero is meaningful (e.g. no countdown, no grace period). */
  allowZero: boolean
}

export const TIMING_FIELDS: TimingField[] = [
  { key: "countdownMs", label: "Countdown", allowZero: true },
  { key: "greenMinMs", label: "Green min", allowZero: false },
  { key: "greenMaxMs", label: "Green max", allowZero: false },
  { key: "redGraceMs", label: "Red grace", allowZero: true },
  { key: "redMinMs", label: "Red min", allowZero: false },
  { key: "redMaxMs", label: "Red max", allowZero: false },
  { key: "roundTimeoutMs", label: "Round timeout", allowZero: false },
  { key: "unknownAbortMs", label: "Source-loss timeout", allowZero: false },
]

export type TimingForm = Record<TimingKey, string>

export function toForm(config: GameConfig): TimingForm {
  const form = {} as TimingForm
  for (const field of TIMING_FIELDS) form[field.key] = String(config[field.key] / 1000)
  return form
}

export interface ParseResult {
  values: Partial<Record<TimingKey, number>>
  /** One message per problem; empty when the form is valid. */
  errors: string[]
}

/** Seconds (text) -> milliseconds, with the same rules the backend enforces. */
export function parseForm(form: TimingForm): ParseResult {
  const values: Partial<Record<TimingKey, number>> = {}
  const errors: string[] = []
  for (const field of TIMING_FIELDS) {
    const text = form[field.key].trim().replace(",", ".")
    const seconds = Number(text)
    if (text === "" || !Number.isFinite(seconds)) {
      errors.push(`${field.label}: enter a number of seconds`)
      continue
    }
    const ms = Math.round(seconds * 1000)
    if (ms < 0 || (ms === 0 && !field.allowZero)) {
      errors.push(`${field.label}: must be ${field.allowZero ? "0 or more" : "greater than 0"}`)
      continue
    }
    values[field.key] = ms
  }
  const { greenMinMs, greenMaxMs, redMinMs, redMaxMs } = values
  if (greenMinMs !== undefined && greenMaxMs !== undefined && greenMinMs > greenMaxMs) {
    errors.push("Green min must not exceed green max")
  }
  if (redMinMs !== undefined && redMaxMs !== undefined && redMinMs > redMaxMs) {
    errors.push("Red min must not exceed red max")
  }
  return { values, errors }
}
