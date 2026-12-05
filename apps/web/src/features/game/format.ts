import type { Lang } from "@/i18n"

/** "1.5 s" in English, "1,5 с" in Ukrainian. */
export function formatSeconds(ms: number | null, lang: Lang = "en"): string {
  if (ms === null) return "—"
  const value = (Math.max(0, ms) / 1000).toFixed(1)
  return lang === "uk" ? `${value.replace(".", ",")} с` : `${value} s`
}

/** A number with a fixed number of decimals: "192.4" in English, "192,4" in Ukrainian. */
export function formatDecimal(value: number, digits: number, lang: Lang = "en"): string {
  const text = value.toFixed(digits)
  return lang === "uk" ? text.replace(".", ",") : text
}

/** Seconds remaining until `endsAt`, or null when there is no deadline. */
export function remainingMs(endsAt: number | null, sessionMs: number | null): number | null {
  if (endsAt === null || sessionMs === null) return null
  return Math.max(0, endsAt - sessionMs)
}

/** The mock scenario id from a source message like "mock scenario: move". */
export function mockScenarioFromMessage(message: string | null): string {
  const match = /^mock scenario: (\S+)/.exec(message ?? "")
  return match ? match[1] : "still"
}

/** The replay dataset id from a source message like "observation replay 'id' (scripted); ...". */
export function replayDatasetFromMessage(message: string | null): string | null {
  const match = /^observation replay '([^']+)'/.exec(message ?? "")
  return match ? match[1] : null
}

/** Device matrix text -> message key suffix, e.g. "WINNER 2" -> { key: "WINNER", rest: " 2" }. */
export function splitDeviceMessage(message: string): { key: string; rest: string } {
  const known = [
    "WINNER",
    "VIOLATION",
    "ALL OUT",
    "TIME UP",
    "STOPPED",
    "NO SIGNAL",
    "SIGNAL LOST",
    "FINISH",
  ]
  const found = known.find((word) => message === word || message.startsWith(`${word} `))
  if (!found) return { key: "", rest: message }
  return { key: found.replace(" ", "_"), rest: message.slice(found.length) }
}
