import type { MessageKey } from "@/i18n"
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
  /** Message key of the field label. */
  label: MessageKey
  /** Zero is meaningful (e.g. no countdown, no grace period). */
  allowZero: boolean
}

export const TIMING_FIELDS: TimingField[] = [
  { key: "countdownMs", label: "timings.countdown", allowZero: true },
  { key: "greenMinMs", label: "timings.greenMin", allowZero: false },
  { key: "greenMaxMs", label: "timings.greenMax", allowZero: false },
  { key: "redGraceMs", label: "timings.redGrace", allowZero: true },
  { key: "redMinMs", label: "timings.redMin", allowZero: false },
  { key: "redMaxMs", label: "timings.redMax", allowZero: false },
  { key: "roundTimeoutMs", label: "timings.roundTimeout", allowZero: false },
  { key: "unknownAbortMs", label: "timings.unknownAbort", allowZero: false },
]

export type TimingForm = Record<TimingKey, string>

export function toForm(config: GameConfig): TimingForm {
  const form = {} as TimingForm
  for (const field of TIMING_FIELDS) form[field.key] = String(config[field.key] / 1000)
  return form
}

/** A validation problem as data; the UI turns it into a sentence in the current language. */
export type TimingProblem =
  | { kind: "number" | "zeroOrMore" | "positive"; label: MessageKey }
  | { kind: "greenRange" | "redRange" }

export interface ParseResult {
  values: Partial<Record<TimingKey, number>>
  /** One entry per problem; empty when the form is valid. */
  errors: TimingProblem[]
}

/** Seconds (text) -> milliseconds, with the same rules the backend enforces. */
export function parseForm(form: TimingForm): ParseResult {
  const values: Partial<Record<TimingKey, number>> = {}
  const errors: TimingProblem[] = []
  for (const field of TIMING_FIELDS) {
    const text = form[field.key].trim().replace(",", ".")
    const seconds = Number(text)
    if (text === "" || !Number.isFinite(seconds)) {
      errors.push({ kind: "number", label: field.label })
      continue
    }
    const ms = Math.round(seconds * 1000)
    if (ms < 0 || (ms === 0 && !field.allowZero)) {
      errors.push({ kind: field.allowZero ? "zeroOrMore" : "positive", label: field.label })
      continue
    }
    values[field.key] = ms
  }
  const { greenMinMs, greenMaxMs, redMinMs, redMaxMs } = values
  if (greenMinMs !== undefined && greenMaxMs !== undefined && greenMinMs > greenMaxMs) {
    errors.push({ kind: "greenRange" })
  }
  if (redMinMs !== undefined && redMaxMs !== undefined && redMinMs > redMaxMs) {
    errors.push({ kind: "redRange" })
  }
  return { values, errors }
}
