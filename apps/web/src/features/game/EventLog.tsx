import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { useGameStore } from "@/stores/gameStore"
import { formatSeconds } from "./format"

export function EventLog() {
  const log = useGameStore((s) => s.log)
  const observation = useGameStore((s) => s.lastObservation)

  return (
    <Card>
      <CardHeader>
        <CardTitle>Events</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        {observation && (
          <p className="text-xs text-zinc-500">
            Last observation: {observation.motion} ({observation.quality}) from{" "}
            {observation.sourceId}
            {observation.trackId ? ` · ${observation.trackId}` : ""}
          </p>
        )}
        {log.length === 0 ? (
          <p className="text-sm text-zinc-500">Nothing yet.</p>
        ) : (
          <ul className="flex max-h-56 flex-col gap-1 overflow-y-auto text-sm">
            {log.map((entry) => (
              <li key={entry.id} className="flex justify-between gap-3">
                <span>{entry.text}</span>
                <span className="shrink-0 text-zinc-500">{formatSeconds(entry.sessionTimeMs)}</span>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
