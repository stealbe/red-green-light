import { useCallback, useEffect, useSyncExternalStore } from "react"
import { Button } from "@/components/ui/button"
import { formatDecimal } from "@/features/game/format"
import { SCENE } from "@/features/game/scene"
import type { DemoServer } from "@/demo/server"
import { useLangStore } from "@/i18n"
import { useT } from "@/i18n/useT"
import { useGameStore } from "@/stores/gameStore"
import { lanesFor } from "./lanes"

/**
 * "Play it yourself": hold a button (or Space) to make the simulated person walk. It sits right
 * under the 3D picture so the cause and the effect are in the same place.
 */
export function PlayPanel({ server }: { server: DemoServer }) {
  const t = useT()
  const lang = useLangStore((s) => s.lang)
  const game = useGameStore((s) => s.game)
  const config = useGameStore((s) => s.config)
  const source = useGameStore((s) => s.source)
  const connection = useGameStore((s) => s.connection)
  const setSource = useGameStore((s) => s.setSource)
  const subscribe = useCallback((listener: () => void) => server.lab.subscribe(listener), [server])
  const summary = useSyncExternalStore(subscribe, () => server.lab.summary())

  const phase = game?.phase ?? "idle"
  const running = ["countdown", "green", "red_grace", "red"].includes(phase)
  const interactive = source?.message === "mock scenario: interactive"
  const mode = game?.gameMode ?? "B"
  const lanes = lanesFor(mode, config?.playerCount ?? 2)
  const first = lanes[0]
  const live = connection === "live"

  // Space = hold to move the first participant (mode B: the person in the zone).
  useEffect(() => {
    if (!interactive || !live) return
    const set = (moving: boolean) => (event: KeyboardEvent) => {
      if (event.code !== "Space" || event.repeat) return
      const target = event.target as HTMLElement | null
      if (target && ["INPUT", "SELECT", "TEXTAREA"].includes(target.tagName)) return
      event.preventDefault()
      server.driveLane(first, { moving })
    }
    const down = set(true)
    const up = set(false)
    window.addEventListener("keydown", down)
    window.addEventListener("keyup", up)
    return () => {
      window.removeEventListener("keydown", down)
      window.removeEventListener("keyup", up)
      server.driveLane(first, { moving: false })
    }
  }, [interactive, live, first, server])

  if (!interactive) {
    return (
      <p className="text-sm text-amber-400">
        {t("play.scripted")}{" "}
        <button
          type="button"
          className="underline underline-offset-2"
          disabled={running}
          onClick={() => void setSource("mock", "interactive")}
        >
          {t("play.switch")}
        </button>
      </p>
    )
  }

  return (
    <div className="flex flex-col gap-2 rounded-md border border-zinc-800 bg-zinc-900/60 p-3">
      <p className="text-sm font-medium">{t("play.title")}</p>
      <div className="flex flex-wrap gap-2">
        {lanes.map((lane) => {
          const link = summary.links.find((l) => l.id === lane)
          return (
            <div key={lane} className="flex items-center gap-3">
              <Button
                type="button"
                disabled={!live}
                className="touch-none select-none"
                onPointerDown={(e) => {
                  e.currentTarget.setPointerCapture(e.pointerId)
                  server.driveLane(lane, { moving: true })
                }}
                onPointerUp={() => server.driveLane(lane, { moving: false })}
                onPointerCancel={() => server.driveLane(lane, { moving: false })}
                onLostPointerCapture={() => server.driveLane(lane, { moving: false })}
              >
                {lane === "zone"
                  ? t("play.hold")
                  : t("play.holdPlayer", { id: lane.replace("track-", "") })}
              </Button>
              {mode === "A" && link && (
                <span className="font-mono text-xs text-zinc-400">
                  {t("play.position", {
                    y: formatDecimal(link.y, 1, lang),
                    length: SCENE.lengthM,
                  })}
                </span>
              )}
            </div>
          )
        })}
      </div>
      <p className="text-xs text-zinc-400">{t("play.hint")}</p>
      <p className="text-xs text-zinc-500">
        {mode === "A" ? t("play.hintFinish") : t("play.hintHost")}
      </p>
    </div>
  )
}
