import type { ReactNode } from "react"
import { Button } from "@/components/ui/button"
import type { CsiLab } from "@/csi/lab"
import { CsiCard } from "@/features/csi/CsiCard"
import { useT } from "@/i18n/useT"
import type { Transport } from "@/services/ws"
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
import { errorText } from "./errorText"
import { useRealtime } from "./hooks"

export function Dashboard({
  transport,
  notice,
  embedded = false,
  csi,
  overlay,
  hint,
}: {
  transport: Transport
  notice?: ReactNode
  /**
   * Inside another page (landing): no page chrome, and a stripped-down layout: the host's controls
   * are icon buttons on the picture, with no engineering selectors, device card, timeline or timings
   * card (the timings open from a gear button).
   */
  embedded?: boolean
  /** The synthetic radio channel (landing demo): drawn in the room and explained in a card. */
  csi?: CsiLab
  /** Controls drawn on the 3D picture (the landing's "hold to move" button). */
  overlay?: ReactNode
  /** A line of text under the picture. */
  hint?: ReactNode
}) {
  useRealtime(transport)
  const Root = embedded ? "div" : "main"
  const t = useT()
  const error = useGameStore((s) => s.commandError ?? s.error)
  const dismiss = useGameStore((s) => s.dismissError)

  return (
    <Root
      className={
        embedded
          ? "flex flex-col gap-4 text-zinc-100"
          : "mx-auto flex min-h-screen max-w-6xl flex-col gap-4 bg-zinc-950 p-4 text-zinc-100"
      }
    >
      <StatusBar embedded={embedded} />
      {notice}
      {error && (
        <div
          role="alert"
          className="flex items-center justify-between rounded-md border border-red-900 bg-red-950/60 px-3 py-2 text-sm text-red-200"
        >
          <span>{errorText(t, error.code, error.message)}</span>
          <Button size="sm" variant="ghost" onClick={dismiss}>
            {t("common.dismiss")}
          </Button>
        </div>
      )}

      {/* The picture and the controls side by side: what you press and what happens stay together. */}
      <div className="grid gap-4 lg:grid-cols-5">
        <div className="flex flex-col gap-4 lg:col-span-3">
          <FieldCard lab={csi ?? null} footer={hint} overlay={overlay} hostBar={embedded} />
          {csi && <CsiCard lab={csi} />}
        </div>
        <div className="flex flex-col gap-4 lg:sticky lg:top-4 lg:col-span-2 lg:max-h-[calc(100vh-2rem)] lg:self-start lg:overflow-y-auto">
          <TrafficLight />
          {!embedded && <Controls />}
          <PlayersCard />
          {embedded && <EventLog />}
        </div>
      </div>

      {!embedded && (
        <div className="grid gap-4 md:grid-cols-2">
          <DeviceCard />
          <EventLog />
          <DiagnosticsCard />
          <TimingsCard />
        </div>
      )}
    </Root>
  )
}
