import { useEffect } from "react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import type { DemoServer } from "@/demo/server"
import { PHASE_LABEL } from "@/features/game/format"
import { cn } from "@/lib/utils"
import { useGameStore } from "@/stores/gameStore"
import { lanesFor } from "./lanes"

const RUNNING = ["countdown", "green", "red_grace", "red"]

/** Hold-to-move controls: the visitor plays the participant(s) of the simulation. */
export function TryItCard({ server }: { server: DemoServer }) {
  const game = useGameStore((s) => s.game)
  const config = useGameStore((s) => s.config)
  const source = useGameStore((s) => s.source)
  const setSource = useGameStore((s) => s.setSource)

  const phase = game?.phase ?? "idle"
  const running = RUNNING.includes(phase)
  const interactive = source?.message === "mock scenario: interactive"
  const mode = game?.gameMode ?? "B"
  const lanes = lanesFor(mode, config?.playerCount ?? 2)
  const first = lanes[0]

  // Space = hold to move the first participant (mode B: the player in the zone).
  useEffect(() => {
    if (!interactive || !running) return
    const set = (moving: boolean) => (event: KeyboardEvent) => {
      if (event.code !== "Space" || event.repeat) return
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
  }, [interactive, running, first, server])

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          Play it yourself
          <span className="text-sm font-normal text-zinc-400">{PHASE_LABEL[phase]}</span>
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <ol className="list-decimal space-y-1 pl-5 text-sm text-zinc-300">
          <li>
            Press <strong>Start round</strong> in the controls below.
          </li>
          <li>
            Hold the button (or <kbd className="rounded border border-zinc-600 px-1">Space</kbd>) to
            move while the light is <span className="text-green-400">GREEN</span>.
          </li>
          <li>
            Let go when it turns <span className="text-red-400">RED</span>. Moving on RED ends your
            round (a short grace period gives you time to stop).
          </li>
          <li>
            {mode === "A"
              ? "Mode A: press “Step into the finish” during GREEN to win."
              : "Mode B: confirm the finish as the host during GREEN."}
          </li>
        </ol>

        {!interactive ? (
          <p className="text-sm text-amber-400">
            A scripted source is selected, so no one is controlling the player.{" "}
            <button
              type="button"
              className="underline underline-offset-2"
              disabled={running}
              onClick={() => void setSource("mock", "interactive")}
            >
              Switch to the interactive scenario
            </button>
          </p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {lanes.map((lane) => (
              <div key={lane} className="flex gap-2">
                <Button
                  type="button"
                  disabled={!running}
                  className={cn("touch-none select-none")}
                  onPointerDown={(e) => {
                    e.currentTarget.setPointerCapture(e.pointerId)
                    server.driveLane(lane, { moving: true })
                  }}
                  onPointerUp={() => server.driveLane(lane, { moving: false })}
                  onPointerCancel={() => server.driveLane(lane, { moving: false })}
                  onLostPointerCapture={() => server.driveLane(lane, { moving: false })}
                >
                  {lane === "zone"
                    ? "Hold to MOVE"
                    : `Hold to move ${lane.replace("track-", "player ")}`}
                </Button>
                {mode === "A" && (
                  <Button
                    type="button"
                    variant="outline"
                    disabled={!running}
                    onClick={() => server.driveLane(lane, { atFinish: true })}
                  >
                    Step into the finish
                  </Button>
                )}
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
