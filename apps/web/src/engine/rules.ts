import type {
  GameConfig,
  GameMode,
  GamePhase,
  PlayerState,
  RoundEndReason,
} from "@/types/contracts"
import type { EngineObservation } from "./types"

export interface Verdict {
  /** The participant the observation is about (null if anonymous or unattributable). */
  playerId: string | null
  violation: boolean
  finish: boolean
}

export interface RuleView {
  phase: GamePhase
  players: readonly PlayerState[]
  config: GameConfig
}

export interface RuleSet {
  supportsManualFinish: boolean
  evaluate(view: RuleView, observation: EngineObservation): Verdict
  /** Called after the violator is eliminated; null means the round continues. */
  roundEndAfterViolation(view: RuleView): RoundEndReason | null
}

const NOTHING: Verdict = { playerId: null, violation: false, finish: false }

/** Only a VALID observation is evidence; UNKNOWN/uncertain never penalizes. */
function isDecisive(observation: EngineObservation): boolean {
  return observation.quality === "valid"
}

function isRedMove(view: RuleView, observation: EngineObservation): boolean {
  return view.phase === "red" && isDecisive(observation) && observation.motion === "move"
}

/** Build B: one participant or anonymous zone motion; the host confirms the finish. */
const modeB: RuleSet = {
  supportsManualFinish: true,
  evaluate(view, observation) {
    const sole = view.players.length === 1 ? view.players[0] : null
    if (observation.scope === "person" && sole === null) return NOTHING
    const attributable = sole === null || sole.status === "active"
    return {
      playerId: sole?.id ?? null,
      violation: attributable && isRedMove(view, observation),
      finish: false,
    }
  },
  roundEndAfterViolation: () => "violation",
}

/** Build A: tracked participants; only person-scoped observations of a bound track count. */
const modeA: RuleSet = {
  supportsManualFinish: false,
  evaluate(view, observation) {
    if (observation.scope !== "person") return NOTHING
    const player = view.players.find((p) => p.trackId === observation.trackId)
    if (!player) return NOTHING
    const active = player.status === "active"
    return {
      playerId: player.id,
      violation: active && isRedMove(view, observation),
      finish:
        active &&
        view.phase === "green" &&
        isDecisive(observation) &&
        observation.zoneId === view.config.finishZoneId,
    }
  },
  roundEndAfterViolation: (view) =>
    view.players.some((p) => p.status === "active") ? null : "all_eliminated",
}

export function rulesFor(mode: GameMode): RuleSet {
  return mode === "A" ? modeA : modeB
}
