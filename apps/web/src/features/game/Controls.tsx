import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { useGameStore } from "@/stores/gameStore"
import type { SourceMode } from "@/types/contracts"
import { mockScenarioFromMessage, replayDatasetFromMessage } from "./format"

const SCENARIOS = [
  { id: "still", label: "Still (calm)" },
  { id: "move", label: "Move (violates on RED)" },
  { id: "unknown", label: "Unknown (source loss)" },
  { id: "finish", label: "Finish (mode A)" },
]

const SOURCES: { mode: SourceMode; label: string }[] = [
  { mode: "mock", label: "Mock (engineering)" },
  { mode: "replay", label: "Replay (observations)" },
]

const selectClass =
  "h-9 w-full rounded-md border border-zinc-700 bg-zinc-900 px-2 text-sm disabled:opacity-50"

export function Controls() {
  const connection = useGameStore((s) => s.connection)
  const game = useGameStore((s) => s.game)
  const config = useGameStore((s) => s.config)
  const source = useGameStore((s) => s.source)
  const datasets = useGameStore((s) => s.datasets)
  const busy = useGameStore((s) => s.busy)
  const { start, stop, reset, finish, setMode, setPlayerCount, setSource, applyRecommended } =
    useGameStore.getState()

  const phase = game?.phase ?? "idle"
  const live = connection === "live" && game !== null
  const enabled = live && !busy
  const running = ["countdown", "green", "red_grace", "red"].includes(phase)
  const canConfigure = enabled && phase === "idle"

  const sourceMode: SourceMode = source?.mode ?? "mock"
  const scenario = mockScenarioFromMessage(source?.message ?? null)
  const dataset = replayDatasetFromMessage(source?.message ?? null)

  function changeSource(mode: SourceMode) {
    if (mode === "replay") {
      const first = datasets[0]?.datasetId
      if (first) void setSource("replay", first)
    } else {
      void setSource("mock", "still")
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Host controls</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <div className="grid grid-cols-2 gap-2">
          <Button onClick={() => void start()} disabled={!enabled || phase !== "idle"}>
            Start round
          </Button>
          <Button variant="secondary" onClick={() => void stop()} disabled={!enabled || !running}>
            Stop
          </Button>
          <Button
            variant="outline"
            onClick={() => void finish()}
            disabled={!enabled || phase !== "green" || game?.gameMode !== "B"}
            title="Build B only, during GREEN"
          >
            Confirm finish
          </Button>
          <Button
            variant="outline"
            onClick={() => void reset()}
            disabled={!enabled || phase === "idle"}
          >
            Reset
          </Button>
        </div>
        {!live && (
          <p className="text-sm text-amber-400">
            Controls are disabled until the server state is refreshed.
          </p>
        )}

        <div className="grid gap-3 sm:grid-cols-3">
          <div className="grid gap-1.5">
            <Label htmlFor="mode">Game mode</Label>
            <select
              id="mode"
              className={selectClass}
              value={config?.gameMode ?? "B"}
              disabled={!canConfigure || config === null}
              onChange={(e) => void setMode(e.target.value as "A" | "B")}
            >
              <option value="B">B — minimal</option>
              <option value="A">A — full</option>
            </select>
          </div>
          <div className="grid gap-1.5">
            <Label htmlFor="players">Players</Label>
            <select
              id="players"
              className={selectClass}
              value={config?.playerCount ?? 1}
              disabled={!canConfigure || config?.gameMode !== "A"}
              onChange={(e) => void setPlayerCount(Number(e.target.value))}
            >
              {[1, 2, 3, 4].map((n) => (
                <option key={n} value={n} disabled={(config?.gameMode === "A") !== n > 1}>
                  {n}
                </option>
              ))}
            </select>
          </div>
          <div className="grid gap-1.5">
            <Label htmlFor="source">Source</Label>
            <select
              id="source"
              className={selectClass}
              value={sourceMode}
              disabled={!canConfigure}
              onChange={(e) => changeSource(e.target.value as SourceMode)}
            >
              {SOURCES.map((s) => (
                <option
                  key={s.mode}
                  value={s.mode}
                  disabled={s.mode === "replay" && datasets.length === 0}
                >
                  {s.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        {sourceMode === "replay" ? (
          <div className="grid gap-1.5">
            <Label htmlFor="dataset">Replay dataset</Label>
            <div className="flex gap-2">
              <select
                id="dataset"
                className={selectClass}
                value={dataset ?? ""}
                disabled={!canConfigure}
                onChange={(e) => void setSource("replay", e.target.value)}
              >
                {datasets.map((d) => (
                  <option key={d.datasetId} value={d.datasetId}>
                    {d.datasetId} · mode {d.gameMode}
                  </option>
                ))}
              </select>
              <Button
                variant="outline"
                disabled={!canConfigure || !dataset}
                onClick={() => dataset && void applyRecommended(dataset)}
                title="Set mode, players and timings that this recording was scripted for"
              >
                Apply recommended config
              </Button>
            </div>
            <p className="text-xs text-zinc-500">
              {datasets.find((d) => d.datasetId === dataset)?.description}
            </p>
          </div>
        ) : (
          <div className="grid gap-1.5">
            <Label htmlFor="scenario">Mock scenario</Label>
            <select
              id="scenario"
              className={selectClass}
              value={scenario}
              disabled={!canConfigure}
              onChange={(e) => void setSource("mock", e.target.value)}
            >
              {SCENARIOS.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>
        )}
        <p className="text-xs text-zinc-500">
          Mock and replayed observations are for engineering and regression only; they do not
          demonstrate real Wi-Fi sensing.
        </p>
      </CardContent>
    </Card>
  )
}
