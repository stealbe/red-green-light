import { Card, CardContent } from "@/components/ui/card"
import { cn } from "@/lib/utils"
import { useGameStore } from "@/stores/gameStore"
import { PHASE_LABEL, REASON_LABEL, formatSeconds, remainingMs } from "./format"
import { useSessionTime } from "./hooks"

export function TrafficLight() {
  const game = useGameStore((s) => s.game)
  const sessionMs = useSessionTime()
  const phase = game?.phase ?? "idle"

  const redOn = phase === "red" || phase === "red_grace"
  const greenOn = phase === "green"
  const left = remainingMs(game?.phaseEndsAtSessionMs ?? null, sessionMs)
  const roundLeft = remainingMs(game?.roundEndsAtSessionMs ?? null, sessionMs)

  return (
    <Card>
      <CardContent className="flex flex-col items-center gap-4 py-6">
        <div className="flex gap-6" aria-label="Traffic light">
          <div
            className={cn(
              "size-24 rounded-full border-4 transition-all",
              redOn
                ? "border-red-300 bg-red-500 shadow-[0_0_40px_10px_rgba(239,68,68,0.55)]"
                : "border-zinc-700 bg-red-950",
              phase === "red_grace" && "opacity-70",
            )}
            data-testid="red-light"
          />
          <div
            className={cn(
              "size-24 rounded-full border-4 transition-all",
              greenOn
                ? "border-green-300 bg-green-500 shadow-[0_0_40px_10px_rgba(34,197,94,0.55)]"
                : "border-zinc-700 bg-green-950",
            )}
            data-testid="green-light"
          />
        </div>

        <div className="text-center">
          <p className="text-2xl font-semibold">{PHASE_LABEL[phase]}</p>
          {phase === "red_grace" && (
            <p className="text-sm text-amber-400">Grace period: movement is not penalized yet</p>
          )}
          {left !== null && phase !== "finished" && (
            <p className="text-sm text-zinc-400">Phase ends in {formatSeconds(left)}</p>
          )}
          {roundLeft !== null && phase !== "finished" && (
            <p className="text-sm text-zinc-500">Round timeout in {formatSeconds(roundLeft)}</p>
          )}
          {game?.result && (
            <p className="mt-2 text-lg">
              {REASON_LABEL[game.result.reason]}
              {game.result.winnerId && ` — player ${game.result.winnerId}`}
            </p>
          )}
        </div>
      </CardContent>
    </Card>
  )
}
