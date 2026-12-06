import { FootprintsIcon } from "lucide-react"
import { useCallback, useEffect, useSyncExternalStore } from "react"
import { Button } from "@/components/ui/button"
import { formatDecimal } from "@/features/game/format"
import { SCENE } from "@/features/game/scene"
import type { DemoServer } from "@/demo/server"
import { useLangStore } from "@/i18n"
import { useT } from "@/i18n/useT"
import { useGameStore } from "@/stores/gameStore"
import { lanesFor } from "./lanes"

function useLanes() {
  const game = useGameStore((s) => s.game)
  const config = useGameStore((s) => s.config)
  const mode = game?.gameMode ?? "B"
  return { mode, lanes: lanesFor(mode, config?.playerCount ?? 2) }
}

/**
 * "Play it yourself", drawn on the picture: hold the round button (or Space) to make the simulated
 * person walk. The cause and the effect are in the same place, and there is no text to read.
 */
export function PlayPad({ server }: { server: DemoServer }) {
  const t = useT()
  const lang = useLangStore((s) => s.lang)
  const source = useGameStore((s) => s.source)
  const connection = useGameStore((s) => s.connection)
  const subscribe = useCallback((listener: () => void) => server.lab.subscribe(listener), [server])
  const summary = useSyncExternalStore(subscribe, () => server.lab.summary())
  const { mode, lanes } = useLanes()
  const first = lanes[0]
  const players = useGameStore((s) => s.game?.players)
  const interactive = source?.message === "mock scenario: interactive"
  const live = connection === "live"
  // Eliminated or finished players cannot move again until the round is reset.
  const lockedLane = (lane: string) =>
    players?.some((p) => p.trackId === lane && p.status !== "active") ?? false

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

  if (!interactive) return null

  return (
    <div className="absolute bottom-3 left-3 flex flex-col gap-2">
      {lanes.map((lane) => {
        const link = summary.links.find((l) => l.id === lane)
        const label =
          lane === "zone"
            ? t("play.hold")
            : t("play.holdPlayer", { id: lane.replace("track-", "") })
        return (
          <div key={lane} className="flex items-center gap-2">
            <Button
              type="button"
              size="icon-lg"
              disabled={!live || lockedLane(lane)}
              className="relative size-14 touch-none rounded-full select-none"
              aria-label={label}
              title={`${label} (Space)`}
              onPointerDown={(e) => {
                e.currentTarget.setPointerCapture(e.pointerId)
                server.driveLane(lane, { moving: true })
              }}
              onPointerUp={() => server.driveLane(lane, { moving: false })}
              onPointerCancel={() => server.driveLane(lane, { moving: false })}
              onLostPointerCapture={() => server.driveLane(lane, { moving: false })}
            >
              <FootprintsIcon className="size-7" />
              {lane !== "zone" && (
                <span className="absolute -top-1 -right-1 grid size-5 place-items-center rounded-full bg-sky-500 text-[11px] font-bold text-white">
                  {lane.replace("track-", "")}
                </span>
              )}
            </Button>
            {mode === "A" && link && (
              <span className="rounded bg-zinc-950/80 px-1.5 py-0.5 font-mono text-xs text-zinc-300">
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
  )
}

/** One line under the picture: what the buttons on it do. */
export function PlayHint() {
  const t = useT()
  const { mode } = useLanes()
  return (
    <p className="text-xs text-zinc-400">
      {t("play.hint")} {mode === "A" ? t("play.hintFinish") : t("play.hintHost")}
    </p>
  )
}
