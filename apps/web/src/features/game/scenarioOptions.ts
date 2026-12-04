import { createContext } from "react"

export interface ScenarioOption {
  id: string
  label: string
}

export const DEFAULT_SCENARIOS: ScenarioOption[] = [
  { id: "still", label: "Still (calm)" },
  { id: "move", label: "Move (violates on RED)" },
  { id: "unknown", label: "Unknown (source loss)" },
  { id: "finish", label: "Finish (mode A)" },
]

/** Mock scenarios offered by the source selector; the landing page adds an interactive one. */
export const ScenarioOptions = createContext<ScenarioOption[]>(DEFAULT_SCENARIOS)
