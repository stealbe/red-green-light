import { Card, CardContent } from "@/components/ui/card"
import { useLangStore } from "@/i18n"
import { useT } from "@/i18n/useT"
import { cn } from "@/lib/utils"
import { useGameStore } from "@/stores/gameStore"
import { formatSeconds, remainingMs } from "./format"
import { useSessionTime } from "./hooks"

export function TrafficLight() {
  const t = useT()
  const lang = useLangStore((s) => s.lang)
  const game = useGameStore((s) => s.game)
  const sessionMs = useSessionTime()
  const phase = game?.phase ?? "idle"

  const redOn = phase === "red" || phase === "red_grace"
  const greenOn = phase === "green"
  const left = remainingMs(game?.phaseEndsAtSessionMs ?? null, sessionMs)
  const roundLeft = remainingMs(game?.roundEndsAtSessionMs ?? null, sessionMs)

  return (
    <Card>
      <CardContent className="flex items-center gap-5 py-4">
        <div className="flex gap-3" aria-label={t("light.aria")}>
          <div
            className={cn(
              "size-16 shrink-0 rounded-full border-4 transition-all",
              redOn
                ? "border-red-300 bg-red-500 shadow-[0_0_30px_8px_rgba(239,68,68,0.55)]"
                : "border-zinc-700 bg-red-950",
              phase === "red_grace" && "opacity-70",
            )}
            data-testid="red-light"
          />
          <div
            className={cn(
              "size-16 shrink-0 rounded-full border-4 transition-all",
              greenOn
                ? "border-green-300 bg-green-500 shadow-[0_0_30px_8px_rgba(34,197,94,0.55)]"
                : "border-zinc-700 bg-green-950",
            )}
            data-testid="green-light"
          />
        </div>

        <div className="min-w-0">
          <p className="text-xl font-semibold leading-tight">{t(`phase.${phase}`)}</p>
          {phase === "red_grace" && (
            <p className="text-sm text-amber-400">{t("light.graceNote")}</p>
          )}
          {left !== null && phase !== "finished" && (
            <p className="text-sm text-zinc-400">
              {t("light.phaseEnds", { time: formatSeconds(left, lang) })}
            </p>
          )}
          {roundLeft !== null && phase !== "finished" && (
            <p className="text-xs text-zinc-500">
              {t("light.roundTimeout", { time: formatSeconds(roundLeft, lang) })}
            </p>
          )}
          {game?.result && (
            <p className="mt-1 text-lg">
              {t(`reason.${game.result.reason}`)}
              {game.result.winnerId && t("light.winnerSuffix", { id: game.result.winnerId })}
            </p>
          )}
        </div>
      </CardContent>
    </Card>
  )
}
