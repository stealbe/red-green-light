import { lazy, Suspense } from "react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { useGameStore } from "@/stores/gameStore"
import { PHASE_COLOR } from "./timeline"

const DiagnosticsChart = lazy(() => import("./DiagnosticsChart"))

const LEGEND = [
  ["countdown", "Countdown"],
  ["green", "Green"],
  ["red_grace", "Red grace"],
  ["red", "Red"],
] as const

export function DiagnosticsCard() {
  const hasData = useGameStore((s) => s.history.samples.length > 0)
  const source = useGameStore((s) => s.source)

  return (
    <Card className="md:col-span-2">
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          Motion timeline
          <span className="text-xs font-normal text-zinc-500">
            source: {source?.mode ?? "—"} · sampled ~5 Hz · not raw CSI
          </span>
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-2">
        <div className="flex flex-wrap gap-3 text-xs text-zinc-400">
          {LEGEND.map(([phase, label]) => (
            <span key={phase} className="flex items-center gap-1">
              <span className="size-3 rounded-sm" style={{ background: PHASE_COLOR[phase] }} />
              {label}
            </span>
          ))}
          <span>✕ = not valid evidence (unknown)</span>
          <span className="text-red-300">┆ = violation</span>
        </div>
        {hasData ? (
          <Suspense fallback={<p className="text-sm text-zinc-500">Loading chart…</p>}>
            <DiagnosticsChart />
          </Suspense>
        ) : (
          <p className="text-sm text-zinc-500">Start a round to see observations over time.</p>
        )}
      </CardContent>
    </Card>
  )
}
