import { Badge } from "@/components/ui/badge"
import { env } from "@/config/env"
import { useT } from "@/i18n/useT"
import type { ConnectionStatus } from "@/services/ws"
import { useGameStore } from "@/stores/gameStore"
import { LanguageSwitch } from "./LanguageSwitch"

export function StatusBar({ embedded = false }: { embedded?: boolean }) {
  const t = useT()
  const connection: ConnectionStatus = useGameStore((s) => s.connection)
  const source = useGameStore((s) => s.source)
  const game = useGameStore((s) => s.game)
  const Title = embedded ? "h3" : "h1"

  return (
    <header className="flex flex-wrap items-center justify-between gap-3">
      <div>
        <Title className="text-xl font-semibold tracking-tight">{env.appName}</Title>
        <p className="text-sm text-zinc-400">
          {t("status.hostDashboard")} · v{env.appVersion}
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        {/* The A/B build is an engineering detail: the landing runs a single mode. */}
        {game && !embedded && (
          <Badge variant="outline">{t("status.mode", { mode: game.gameMode })}</Badge>
        )}
        {source && (
          <Badge
            variant={source.state === "ready" ? "secondary" : "destructive"}
            title={source.message ?? undefined}
          >
            {t("status.source", {
              mode: t(`source.mode.${source.mode}`),
              state: t(`source.state.${source.state}`),
            })}
          </Badge>
        )}
        <Badge variant={connection === "live" ? "default" : "destructive"}>
          {t(`status.connection.${connection}`)}
        </Badge>
        {/* Embedded in a page (landing) the page itself offers the language switch. */}
        {!embedded && <LanguageSwitch />}
      </div>
    </header>
  )
}
