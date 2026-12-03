import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { useGameStore } from "@/stores/gameStore"
import type { PlayerStatus } from "@/types/contracts"

const STATUS_VARIANT: Record<PlayerStatus, "default" | "secondary" | "destructive"> = {
  active: "secondary",
  eliminated: "destructive",
  finished: "default",
}

export function PlayersCard() {
  const game = useGameStore((s) => s.game)
  const players = game?.players ?? []

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          Players
          {game && game.gameMode === "B" && game.phase !== "idle" && (
            <Badge variant="outline">Zone motion: {game.zoneMotion}</Badge>
          )}
        </CardTitle>
      </CardHeader>
      <CardContent>
        {players.length === 0 ? (
          <p className="text-sm text-zinc-500">No active round.</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {players.map((player) => (
              <li
                key={player.id}
                className="flex items-center justify-between rounded-md border border-zinc-800 px-3 py-2"
              >
                <div>
                  <p className="font-medium">Player {player.id}</p>
                  <p className="text-xs text-zinc-500">
                    {player.trackId ? `track ${player.trackId} · ` : ""}
                    {player.motion} · {player.quality}
                    {player.zoneId ? ` · zone ${player.zoneId}` : ""}
                  </p>
                </div>
                <Badge variant={STATUS_VARIANT[player.status]}>{player.status}</Badge>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
