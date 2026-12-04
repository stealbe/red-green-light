import { Button } from "@/components/ui/button"
import { useGameStore } from "@/stores/gameStore"
import { Controls } from "./Controls"
import { DeviceCard } from "./DeviceCard"
import { DiagnosticsCard } from "./DiagnosticsCard"
import { EventLog } from "./EventLog"
import { FieldCard } from "./FieldCard"
import { PlayersCard } from "./PlayersCard"
import { StatusBar } from "./StatusBar"
import { TimingsCard } from "./TimingsCard"
import { TrafficLight } from "./TrafficLight"
import type { Transport } from "@/services/ws"
import type { ReactNode } from "react"
import { useRealtime } from "./hooks"

export function Dashboard({
  transport,
  notice,
  embedded = false,
}: {
  transport: Transport
  notice?: ReactNode
  /** Inside another page (landing): no full-height page chrome. */
  embedded?: boolean
}) {
  useRealtime(transport)
  const Root = embedded ? "div" : "main"
  const error = useGameStore((s) => s.commandError ?? s.error)
  const dismiss = useGameStore((s) => s.dismissError)

  return (
    <Root
      className={
        embedded
          ? "flex flex-col gap-4 text-zinc-100"
          : "mx-auto flex min-h-screen max-w-5xl flex-col gap-4 bg-zinc-950 p-4 text-zinc-100"
      }
    >
      <StatusBar embedded={embedded} />
      {notice}
      {error && (
        <div
          role="alert"
          className="flex items-center justify-between rounded-md border border-red-900 bg-red-950/60 px-3 py-2 text-sm text-red-200"
        >
          <span>{error}</span>
          <Button size="sm" variant="ghost" onClick={dismiss}>
            Dismiss
          </Button>
        </div>
      )}
      <div className="grid gap-4 md:grid-cols-2">
        <TrafficLight />
        <Controls />
        <PlayersCard />
        <DeviceCard />
        <FieldCard />
        <DiagnosticsCard />
        <EventLog />
        <TimingsCard />
      </div>
    </Root>
  )
}
