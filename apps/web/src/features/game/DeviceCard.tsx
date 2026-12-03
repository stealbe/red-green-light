import { useEffect, useState } from "react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { cn } from "@/lib/utils"
import { useGameStore } from "@/stores/gameStore"
import { PHASE_LABEL, formatSeconds } from "./format"

const CUE_LABEL = {
  green: "♪ green cue",
  red: "♪♪ red cue",
  violation: "♪♪♪ violation",
  finish: "♪ finish fanfare",
} as const

const CUE_VISIBLE_MS = 2500

/** Remaining time shown on the device: the last value plus local time since it arrived. */
function useDeviceRemaining(): number | null {
  const display = useGameStore((s) => s.device?.display ?? null)
  const receivedAt = useGameStore((s) => s.deviceReceivedAtMs)
  const [now, setNow] = useState(0)
  const counting = display?.remainingMs != null && display.light !== "off"

  useEffect(() => {
    if (!counting) return
    const id = setInterval(() => setNow(performance.now()), 100)
    return () => clearInterval(id)
  }, [counting])

  if (display?.remainingMs == null) return null
  if (!counting) return display.remainingMs
  return Math.max(0, display.remainingMs - Math.max(0, now - receivedAt))
}

/** True for a moment after a sound cue so the speaker indicator visibly "plays". */
function useCuePlaying(): boolean {
  const cue = useGameStore((s) => s.lastCue)
  // `now` only moves when the visibility window of the latest cue has elapsed.
  const [now, setNow] = useState(0)
  useEffect(() => {
    if (!cue) return
    const id = setTimeout(() => setNow(performance.now()), CUE_VISIBLE_MS)
    return () => clearTimeout(id)
  }, [cue])
  return cue !== null && now < cue.atMs + CUE_VISIBLE_MS
}

export function DeviceCard() {
  const device = useGameStore((s) => s.device)
  const game = useGameStore((s) => s.game)
  const cue = useGameStore((s) => s.lastCue)
  const busy = useGameStore((s) => s.busy)
  const connection = useGameStore((s) => s.connection)
  const setLink = useGameStore((s) => s.setLink)
  const remaining = useDeviceRemaining()
  const playing = useCuePlaying()

  const display = device?.display ?? null
  const unusedInB = game?.gameMode === "B"
  const light = display?.light ?? "off"

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          Virtual controller
          <Badge variant={device?.connected ? "secondary" : "destructive"}>
            {device === null ? "No controller" : device.connected ? "Connected" : "Disconnected"}
          </Badge>
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <div className="flex items-center gap-4">
          <div className="flex flex-col gap-2" aria-label="Device LEDs">
            <div
              data-testid="device-red"
              className={cn(
                "size-7 rounded-full border-2 transition-all",
                light === "red"
                  ? "border-red-300 bg-red-500 shadow-[0_0_14px_3px_rgba(239,68,68,0.6)]"
                  : "border-zinc-700 bg-red-950",
              )}
            />
            <div
              data-testid="device-green"
              className={cn(
                "size-7 rounded-full border-2 transition-all",
                light === "green"
                  ? "border-green-300 bg-green-500 shadow-[0_0_14px_3px_rgba(34,197,94,0.6)]"
                  : "border-zinc-700 bg-green-950",
              )}
            />
          </div>

          {/* A stand-in for the 64x32 HUB75 matrix. */}
          <div
            data-testid="device-matrix"
            className="flex h-20 flex-1 flex-col items-center justify-center rounded-md border border-zinc-700 bg-black font-mono"
          >
            {display ? (
              <>
                <span
                  className={cn(
                    "text-lg tracking-wide",
                    light === "red" && "text-red-400",
                    light === "green" && "text-green-400",
                    light === "off" && "text-zinc-400",
                  )}
                >
                  {display.message ?? PHASE_LABEL[display.phase]}
                </span>
                {remaining !== null && display.phase !== "finished" && (
                  <span className="text-sm text-zinc-300">{formatSeconds(remaining)}</span>
                )}
              </>
            ) : (
              <span className="text-sm text-zinc-600">
                {unusedInB ? "not used in mode B" : "idle"}
              </span>
            )}
          </div>

          <div
            data-testid="device-speaker"
            className={cn(
              "flex h-20 w-24 flex-col items-center justify-center rounded-md border text-center text-xs",
              playing ? "border-amber-400 text-amber-300" : "border-zinc-700 text-zinc-600",
            )}
          >
            <span className="text-lg">{playing ? "🔊" : "🔈"}</span>
            {cue && <span>{playing ? CUE_LABEL[cue.cue] : "silent"}</span>}
          </div>
        </div>

        {device?.errorCode && (
          <p className="text-sm text-amber-400" role="status">
            Safe indication active: {device.errorCode}
          </p>
        )}
        <p className="text-xs text-zinc-500">
          Virtual device for engineering. Used in mode A; mode B needs no controller. It does not
          prove physical compatibility.
        </p>
        <div className="flex gap-2">
          <Button
            size="sm"
            variant="outline"
            disabled={busy || connection !== "live" || device === null || !device.connected}
            onClick={() => void setLink(false)}
          >
            Simulate link loss
          </Button>
          <Button
            size="sm"
            variant="outline"
            disabled={busy || connection !== "live" || device === null || device.connected}
            onClick={() => void setLink(true)}
          >
            Restore link
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}
