import type { GamePhase, RoundEndReason } from "@/types/contracts"

export const PHASE_LABEL: Record<GamePhase, string> = {
  idle: "Idle",
  countdown: "Get ready",
  green: "GREEN — move",
  red_grace: "RED — grace",
  red: "RED — freeze",
  finished: "Finished",
}

export const REASON_LABEL: Record<RoundEndReason, string> = {
  winner: "Winner",
  violation: "Violation on RED",
  all_eliminated: "All players eliminated",
  timeout: "Round timed out",
  stopped: "Stopped by host",
  source_unavailable: "Motion source unavailable",
}

export function formatSeconds(ms: number | null): string {
  if (ms === null) return "—"
  return `${(Math.max(0, ms) / 1000).toFixed(1)} s`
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
