import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { useLangStore } from "@/i18n"
import { useT, type TFunction } from "@/i18n/useT"
import type { LogEntry } from "@/stores/reducer"
import { useGameStore } from "@/stores/gameStore"
import { errorText } from "./errorText"
import { formatSeconds } from "./format"

function entryText(t: TFunction, entry: LogEntry): string {
  switch (entry.kind) {
    case "roundStarted":
      return t("events.roundStarted")
    case "violation":
      return entry.playerId
        ? t("events.violationPlayer", { id: entry.playerId })
        : t("events.violationZone")
    case "finished": {
      const reason = t(`reason.${entry.reason}`)
      return entry.winnerId
        ? t("events.finishedWinner", { reason, id: entry.winnerId })
        : t("events.finished", { reason })
    }
    case "error":
      return t("events.error", { message: errorText(t, entry.code, entry.message) })
  }
}

export function EventLog() {
  const t = useT()
  const lang = useLangStore((s) => s.lang)
  const log = useGameStore((s) => s.log)
  const observation = useGameStore((s) => s.lastObservation)

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("events.title")}</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        {observation && (
          <p className="text-xs text-zinc-500">
            {t("events.lastObservation", {
              motion: t(`motion.${observation.motion}`),
              quality: t(`quality.${observation.quality}`),
              source: `${observation.sourceId}${observation.trackId ? ` · ${observation.trackId}` : ""}`,
            })}
          </p>
        )}
        {log.length === 0 ? (
          <p className="text-sm text-zinc-500">{t("events.none")}</p>
        ) : (
          <ul className="flex max-h-56 flex-col gap-1 overflow-y-auto text-sm">
            {log.map((entry) => (
              <li key={entry.id} className="flex justify-between gap-3">
                <span>{entryText(t, entry)}</span>
                <span className="shrink-0 text-zinc-500">
                  {formatSeconds(entry.sessionTimeMs, lang)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
