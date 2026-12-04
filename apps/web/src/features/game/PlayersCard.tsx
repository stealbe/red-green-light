import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { useT } from "@/i18n/useT"
import { useGameStore } from "@/stores/gameStore"
import type { PlayerStatus } from "@/types/contracts"

const STATUS_VARIANT: Record<PlayerStatus, "default" | "secondary" | "destructive"> = {
  active: "secondary",
  eliminated: "destructive",
  finished: "default",
}

export function PlayersCard() {
  const t = useT()
  const game = useGameStore((s) => s.game)
  const players = game?.players ?? []

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          {t("players.title")}
          {game && game.gameMode === "B" && game.phase !== "idle" && (
            <Badge variant="outline">
              {t("players.zoneMotion", { motion: t(`motion.${game.zoneMotion}`) })}
            </Badge>
          )}
        </CardTitle>
      </CardHeader>
      <CardContent>
        {players.length === 0 ? (
          <p className="text-sm text-zinc-500">{t("players.none")}</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {players.map((player) => (
              <li
                key={player.id}
                className="flex items-center justify-between rounded-md border border-zinc-800 px-3 py-2"
              >
                <div>
                  <p className="font-medium">{t("players.player", { id: player.id })}</p>
                  <p className="text-xs text-zinc-500">
                    {player.trackId ? `${t("players.track", { id: player.trackId })} · ` : ""}
                    {t(`motion.${player.motion}`)} · {t(`quality.${player.quality}`)}
                    {player.zoneId ? ` · ${t("players.zone", { id: player.zoneId })}` : ""}
                  </p>
                </div>
                <Badge variant={STATUS_VARIANT[player.status]}>
                  {t(`playerStatus.${player.status}`)}
                </Badge>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
