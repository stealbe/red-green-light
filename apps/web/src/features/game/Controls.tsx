import { useContext } from "react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { useT } from "@/i18n/useT"
import { useGameStore } from "@/stores/gameStore"
import type { SourceMode } from "@/types/contracts"
import { mockScenarioFromMessage, replayDatasetFromMessage } from "./format"
import { ScenarioOptions, datasetDescription, scenarioLabel } from "./scenarioOptions"

const SOURCE_LABEL = {
  mock: "controls.sourceMock",
  replay: "controls.sourceReplay",
  physical: "controls.sourcePhysical",
  simulation: "controls.sourceSimulation",
} as const satisfies Record<SourceMode, string>

const selectClass =
  "h-9 w-full rounded-md border border-zinc-700 bg-zinc-900 px-2 text-sm disabled:opacity-50"

export function Controls() {
  const t = useT()
  const scenarios = useContext(ScenarioOptions)
  const connection = useGameStore((s) => s.connection)
  const game = useGameStore((s) => s.game)
  const config = useGameStore((s) => s.config)
  const source = useGameStore((s) => s.source)
  const datasets = useGameStore((s) => s.datasets)
  const sourceModes = useGameStore((s) => s.sourceModes)
  const busy = useGameStore((s) => s.busy)
  const { start, stop, reset, finish, setMode, setPlayerCount, setSource, applyRecommended } =
    useGameStore.getState()

  const phase = game?.phase ?? "idle"
  const live = connection === "live" && game !== null
  const enabled = live && !busy
  const running = ["countdown", "green", "red_grace", "red"].includes(phase)
  const canConfigure = enabled && phase === "idle"
  const sourceReady = source?.state === "ready"

  const sourceMode: SourceMode = source?.mode ?? "mock"
  const scenario = mockScenarioFromMessage(source?.message ?? null)
  const dataset = replayDatasetFromMessage(source?.message ?? null)
  const datasetInfo = datasets.find((d) => d.datasetId === dataset)
  // the source the server was started with could not be opened (see Coordinator.startup)
  const sourceWarning = source?.message?.split(" | ")[1] ?? null
  const csi = sourceMode === "physical" || sourceMode === "simulation"

  function changeSource(mode: SourceMode) {
    if (mode === "replay") {
      const first = datasets[0]?.datasetId
      if (first) void setSource("replay", first)
    } else if (mode === "mock") {
      void setSource("mock", scenarios[0])
    } else {
      void setSource(mode) // the CSI source the server was started with (receiver or synthetic)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("controls.title")}</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <div className="grid grid-cols-2 gap-2">
          <Button
            onClick={() => void start()}
            disabled={!enabled || phase !== "idle" || !sourceReady}
          >
            {t("controls.start")}
          </Button>
          <Button variant="secondary" onClick={() => void stop()} disabled={!enabled || !running}>
            {t("controls.stop")}
          </Button>
          <Button
            variant="outline"
            onClick={() => void finish()}
            disabled={!enabled || phase !== "green" || game?.gameMode !== "B"}
            title={t("controls.finishHint")}
          >
            {t("controls.finish")}
          </Button>
          <Button
            variant="outline"
            onClick={() => void reset()}
            disabled={!enabled || phase === "idle"}
          >
            {t("controls.reset")}
          </Button>
        </div>
        {!live && <p className="text-sm text-amber-400">{t("controls.disabled")}</p>}
        {live && source?.state === "calibrating" && (
          <p className="text-sm text-amber-400" role="status">
            {t("controls.calibrating")}
          </p>
        )}

        <div className="grid gap-3 sm:grid-cols-3">
          <div className="grid gap-1.5">
            <Label htmlFor="mode">{t("controls.gameMode")}</Label>
            <select
              id="mode"
              className={selectClass}
              value={config?.gameMode ?? "B"}
              disabled={!canConfigure || config === null}
              onChange={(e) => void setMode(e.target.value as "A" | "B")}
            >
              <option value="B">{t("controls.modeB")}</option>
              <option value="A">{t("controls.modeA")}</option>
            </select>
          </div>
          <div className="grid gap-1.5">
            <Label htmlFor="players">{t("controls.players")}</Label>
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
            <Label htmlFor="source">{t("controls.source")}</Label>
            <select
              id="source"
              className={selectClass}
              value={sourceMode}
              disabled={!canConfigure}
              onChange={(e) => changeSource(e.target.value as SourceMode)}
            >
              {sourceModes.map((mode) => (
                <option
                  key={mode}
                  value={mode}
                  disabled={mode === "replay" && datasets.length === 0}
                >
                  {t(SOURCE_LABEL[mode])}
                </option>
              ))}
            </select>
          </div>
        </div>
        {sourceWarning && (
          <p className="text-sm text-amber-400" role="status">
            {t("controls.sourceWarning", { reason: sourceWarning })}
          </p>
        )}

        {csi ? (
          <p className="text-xs text-zinc-500">{source?.message?.split(" | ")[0]}</p>
        ) : sourceMode === "replay" ? (
          <div className="grid gap-1.5">
            <Label htmlFor="dataset">{t("controls.dataset")}</Label>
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
                    {t("controls.datasetOption", { id: d.datasetId, mode: d.gameMode })}
                  </option>
                ))}
              </select>
              <Button
                variant="outline"
                disabled={!canConfigure || !dataset}
                onClick={() => dataset && void applyRecommended(dataset)}
                title={t("controls.applyRecommendedHint")}
              >
                {t("controls.applyRecommended")}
              </Button>
            </div>
            {datasetInfo && (
              <p className="text-xs text-zinc-500">
                {datasetDescription(t, datasetInfo.datasetId, datasetInfo.description)}
              </p>
            )}
          </div>
        ) : (
          <div className="grid gap-1.5">
            <Label htmlFor="scenario">{t("controls.scenario")}</Label>
            <select
              id="scenario"
              className={selectClass}
              value={scenario}
              disabled={!canConfigure}
              onChange={(e) => void setSource("mock", e.target.value)}
            >
              {scenarios.map((id) => (
                <option key={id} value={id}>
                  {scenarioLabel(t, id)}
                </option>
              ))}
            </select>
          </div>
        )}
        <p className="text-xs text-zinc-500">{t("controls.engineeringNote")}</p>
      </CardContent>
    </Card>
  )
}
