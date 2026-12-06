import { FlagIcon, PlayIcon, RotateCcwIcon, SquareIcon, WifiIcon, WifiOffIcon } from "lucide-react"
import type { ReactNode } from "react"
import { Button } from "@/components/ui/button"
import { useT } from "@/i18n/useT"
import { useGameStore } from "@/stores/gameStore"
import { TimingsDialog } from "./TimingsCard"

function Tool({
  label,
  onClick,
  disabled,
  tone = "secondary",
  children,
}: {
  label: string
  onClick: () => void
  disabled: boolean
  tone?: "default" | "secondary"
  children: ReactNode
}) {
  return (
    <Button
      type="button"
      size="icon"
      variant={tone}
      disabled={disabled}
      onClick={onClick}
      aria-label={label}
      title={label}
    >
      {children}
    </Button>
  )
}

/**
 * The host's controls as icon buttons on the picture itself: start, stop, confirm finish, reset,
 * simulate a lost link to the device, and the round timings in a pop-up. Names live in the tooltips
 * and the accessible labels.
 */
export function HostBar() {
  const t = useT()
  const connection = useGameStore((s) => s.connection)
  const game = useGameStore((s) => s.game)
  const source = useGameStore((s) => s.source)
  const device = useGameStore((s) => s.device)
  const busy = useGameStore((s) => s.busy)
  const { start, stop, reset, finish, setLink } = useGameStore.getState()

  const phase = game?.phase ?? "idle"
  const enabled = connection === "live" && game !== null && !busy
  const running = ["countdown", "green", "red_grace", "red"].includes(phase)
  const linkLost = device !== null && !device.connected

  return (
    <>
      <div className="absolute right-3 bottom-3 flex items-center gap-1.5 rounded-xl border border-zinc-700 bg-zinc-950/80 p-1.5 backdrop-blur-sm">
        <Tool
          label={t("controls.start")}
          tone="default"
          disabled={!enabled || phase !== "idle" || source?.state !== "ready"}
          onClick={() => void start()}
        >
          <PlayIcon />
        </Tool>
        <Tool
          label={t("controls.stop")}
          disabled={!enabled || !running}
          onClick={() => void stop()}
        >
          <SquareIcon />
        </Tool>
        {/* Build A decides the finish by position; only build B has the host confirm it. */}
        {game?.gameMode === "B" && (
          <Tool
            label={t("controls.finish")}
            disabled={!enabled || phase !== "green"}
            onClick={() => void finish()}
          >
            <FlagIcon />
          </Tool>
        )}
        <Tool
          label={t("controls.reset")}
          disabled={!enabled || phase === "idle"}
          onClick={() => void reset()}
        >
          <RotateCcwIcon />
        </Tool>
        <span className="mx-0.5 h-6 w-px bg-zinc-700" aria-hidden="true" />
        <Tool
          label={t(linkLost ? "device.linkRestore" : "device.linkLoss")}
          disabled={!enabled || device === null}
          onClick={() => void setLink(linkLost)}
        >
          {linkLost ? <WifiIcon /> : <WifiOffIcon />}
        </Tool>
        <TimingsDialog />
      </div>

      {(linkLost || source?.state === "calibrating") && (
        <p
          role="status"
          className="absolute top-3 left-3 max-w-[60%] rounded-md border border-amber-700/60 bg-amber-950/80 px-2.5 py-1.5 text-xs text-amber-200"
        >
          {linkLost
            ? t("device.safe", { code: device?.errorCode ?? "LINK_DOWN" })
            : t("controls.calibrating")}
        </p>
      )}
    </>
  )
}
