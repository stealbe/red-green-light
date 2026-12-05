import { createContext } from "react"
import { hasKey, type MessageKey } from "@/i18n"
import type { TFunction } from "@/i18n/useT"

/** Mock scenarios every backend offers (their labels are the `scenario.<id>` messages). */
export const DEFAULT_SCENARIOS: string[] = ["still", "move", "unknown", "finish"]

/** Mock scenario IDs offered by the source selector; the landing page adds "interactive". */
export const ScenarioOptions = createContext<string[]>(DEFAULT_SCENARIOS)

export function scenarioLabel(t: TFunction, id: string): string {
  const key = `scenario.${id}`
  return hasKey(key) ? t(key as MessageKey) : id
}

/** Translated description of a replay dataset; falls back to the one shipped with the data. */
export function datasetDescription(t: TFunction, id: string, fallback: string): string {
  const key = `dataset.${id}`
  return hasKey(key) ? t(key as MessageKey) : fallback
}
