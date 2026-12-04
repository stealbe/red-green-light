import type { GameConfig } from "@/types/contracts"

export const DEMO_CONFIG: GameConfig = {
  gameMode: "B",
  playerCount: 1,
  sourceMode: "mock",
  countdownMs: 2000,
  greenMinMs: 3000,
  greenMaxMs: 6000,
  redMinMs: 2000,
  redMaxMs: 4000,
  // A person needs time to react and the detector ~0.4 s of channel data to be sure they stopped.
  redGraceMs: 1000,
  roundTimeoutMs: 60000,
  observationMaxAgeMs: 1000,
  unknownAbortMs: 5000,
  finishZoneId: "finish",
  seed: null,
}

const isInt = (value: unknown): value is number => Number.isInteger(value)

/** The backend's GameConfig rules; returns the first problem or null when the config is valid. */
export function validateConfig(config: GameConfig): string | null {
  const nonNegative: (keyof GameConfig)[] = ["countdownMs", "redGraceMs"]
  const positive: (keyof GameConfig)[] = [
    "greenMinMs",
    "greenMaxMs",
    "redMinMs",
    "redMaxMs",
    "roundTimeoutMs",
    "observationMaxAgeMs",
    "unknownAbortMs",
  ]
  for (const key of nonNegative) {
    const value = config[key]
    if (!isInt(value) || value < 0) return `${key} must be an integer >= 0`
  }
  for (const key of positive) {
    const value = config[key]
    if (!isInt(value) || value <= 0) return `${key} must be an integer > 0`
  }
  if (config.gameMode !== "A" && config.gameMode !== "B") return "gameMode must be A or B"
  if (!isInt(config.playerCount) || config.playerCount < 1 || config.playerCount > 4) {
    return "playerCount must be between 1 and 4"
  }
  if (config.greenMinMs > config.greenMaxMs || config.redMinMs > config.redMaxMs) {
    return "Invalid phase duration range"
  }
  if (config.gameMode === "A" && config.playerCount < 2) return "Game mode A requires 2-4 players"
  if (config.finishZoneId.trim() === "") return "finishZoneId must not be blank"
  if (config.seed !== null && !isInt(config.seed)) return "seed must be an integer or null"
  return null
}
