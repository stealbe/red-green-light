import { Component, lazy, Suspense, useMemo, type ReactNode } from "react"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { useGameStore } from "@/stores/gameStore"
import { SCENE, placePlayers } from "./scene"

const FieldView = lazy(() => import("./FieldView"))

/** WebGL can be unavailable (old GPU, locked-down browser): degrade to a message, not a crash. */
class WebGlBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  render() {
    if (this.state.failed) {
      return (
        <p className="text-sm text-amber-400">3D view is unavailable (WebGL could not start).</p>
      )
    }
    return this.props.children
  }
}

export function FieldCard() {
  const game = useGameStore((s) => s.game)
  const finishZone = useGameStore((s) => s.config?.finishZoneId ?? "finish")
  const players = game?.players
  const placements = useMemo(() => placePlayers(players ?? [], finishZone), [players, finishZone])
  const anyMeasured = placements.some((p) => p.measured)
  const phase = game?.phase ?? "idle"

  return (
    <Card className="md:col-span-2">
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          Field view
          <Badge variant="outline">
            provisional field {SCENE.widthM}×{SCENE.lengthM} m
          </Badge>
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-2">
        <WebGlBoundary>
          <Suspense fallback={<p className="text-sm text-zinc-500">Loading 3D view…</p>}>
            <FieldView placements={placements} phase={phase} />
          </Suspense>
        </WebGlBoundary>
        <p className="text-xs text-zinc-500" data-testid="field-note">
          {placements.length === 0
            ? "Start a round to place the players."
            : anyMeasured
              ? "Positions come from the source and are interpolated for display only."
              : "This source reports no positions: players are shown in lanes (a reported finish zone is shown). Nothing is estimated."}{" "}
          Field size is a placeholder until the scene manifest is agreed.
        </p>
      </CardContent>
    </Card>
  )
}
