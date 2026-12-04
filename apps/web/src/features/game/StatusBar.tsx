import { Badge } from "@/components/ui/badge"
import { env } from "@/config/env"
import { useGameStore } from "@/stores/gameStore"
import type { ConnectionStatus } from "@/services/ws"

const CONNECTION_LABEL: Record<ConnectionStatus, string> = {
  connecting: "Connecting…",
  live: "Live",
  stale: "Stale — reconnecting",
  disconnected: "Disconnected — retrying",
  error: "Incompatible server",
}

export function StatusBar({ embedded = false }: { embedded?: boolean }) {
  const connection = useGameStore((s) => s.connection)
  const source = useGameStore((s) => s.source)
  const game = useGameStore((s) => s.game)

  return (
    <header className="flex flex-wrap items-center justify-between gap-3">
      <div>
        {embedded ? (
          <h3 className="text-xl font-semibold tracking-tight">{env.appName}</h3>
        ) : (
          <h1 className="text-xl font-semibold tracking-tight">{env.appName}</h1>
        )}
        <p className="text-sm text-zinc-400">Host dashboard · v{env.appVersion}</p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        {game && <Badge variant="outline">Mode {game.gameMode}</Badge>}
        {source && (
          <Badge
            variant={source.state === "ready" ? "secondary" : "destructive"}
            title={source.message ?? undefined}
          >
            Source: {source.mode} · {source.state}
          </Badge>
        )}
        <Badge variant={connection === "live" ? "default" : "destructive"}>
          {CONNECTION_LABEL[connection]}
        </Badge>
      </div>
    </header>
  )
}
