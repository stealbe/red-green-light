import {
  Component,
  lazy,
  Suspense,
  useMemo,
  useRef,
  useSyncExternalStore,
  type ReactNode,
} from "react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import type { CsiLab } from "@/csi/lab"
import { useT } from "@/i18n/useT"
import { useGameStore } from "@/stores/gameStore"
import type { ViewApi } from "./FieldView"
import { HostBar } from "./HostBar"
import { degradeAutomatically, setQuality, useQuality } from "./quality"
import { QualityBar } from "./QualityBar"
import { SCENE, placePlayers } from "./scene"
import { ViewGizmo } from "./ViewGizmo"

const FieldView = lazy(() => import("./FieldView"))

/** WebGL can be unavailable (old GPU, locked-down browser): degrade to a message, not a crash. */
class WebGlBoundary extends Component<
  { children: ReactNode; message: string },
  { failed: boolean }
> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  render() {
    if (this.state.failed) return <p className="text-sm text-amber-400">{this.props.message}</p>
    return this.props.children
  }
}

const noopSubscribe = () => () => {}

/** The channel summary (10 Hz), or null when there is no radio channel to show. */
function useRadio(lab: CsiLab | null) {
  const summary = useSyncExternalStore(lab ? lab.subscribe.bind(lab) : noopSubscribe, () =>
    lab ? lab.summary() : null,
  )
  const hasCsi = useGameStore((s) => s.source?.capabilities.rawCsi ?? false)
  return lab && hasCsi ? summary : null
}

export function FieldCard({
  lab = null,
  footer,
  overlay,
  hostBar = false,
}: {
  /** The synthetic radio channel (landing demo); its beams are drawn in the room. */
  lab?: CsiLab | null
  /** Text under the picture (the landing's play hints). */
  footer?: ReactNode
  /** Controls drawn on the picture itself (the landing's "hold to move" button). */
  overlay?: ReactNode
  /** Draw the host's icon toolbar on the picture. */
  hostBar?: boolean
}) {
  const t = useT()
  const { quality } = useQuality()
  const viewRef = useRef<ViewApi | null>(null)
  const game = useGameStore((s) => s.game)
  const finishZone = useGameStore((s) => s.config?.finishZoneId ?? "finish")
  const radio = useRadio(lab)
  const players = game?.players
  const placements = useMemo(() => placePlayers(players ?? [], finishZone), [players, finishZone])
  const anyMeasured = placements.some((p) => p.measured)
  const phase = game?.phase ?? "idle"
  const mode = game?.gameMode ?? "B"
  const zoneState = radio?.links[0]?.state ?? game?.zoneMotion ?? "unknown"

  const note =
    placements.length === 0
      ? t("field.empty")
      : anyMeasured
        ? t("field.measured")
        : t("field.noPositions")

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center justify-between gap-2">
          {t("field.title")}
          <Badge variant="outline">{t("field.badge", { w: SCENE.widthM, l: SCENE.lengthM })}</Badge>
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <div className="relative">
          {quality === "off" ? (
            <div
              data-testid="field-off"
              className="flex h-[460px] flex-col items-center justify-center gap-3 rounded-lg border border-zinc-800 bg-zinc-950 p-6 text-center"
            >
              <p className="text-sm font-medium text-zinc-200">{t("quality.offTitle")}</p>
              <p className="max-w-md text-xs text-zinc-400">{t("quality.offText")}</p>
              <Button type="button" size="sm" onClick={() => setQuality("lite")}>
                {t("quality.enable")}
              </Button>
            </div>
          ) : (
            <>
              <WebGlBoundary message={t("field.unavailable")}>
                <Suspense fallback={<p className="text-sm text-zinc-500">{t("field.loading")}</p>}>
                  <FieldView
                    placements={placements}
                    phase={phase}
                    mode={mode}
                    zoneState={zoneState}
                    radio={radio}
                    viewRef={viewRef}
                    quality={quality}
                    onSlow={degradeAutomatically}
                  />
                </Suspense>
              </WebGlBoundary>
              <ViewGizmo viewRef={viewRef} />
            </>
          )}
          {hostBar && <HostBar />}
          {overlay}
        </div>
        <QualityBar />
        {radio && (
          <ul
            className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-zinc-400"
            data-testid="field-legend"
          >
            <li className="flex items-center gap-1.5">
              <span className="size-2.5 rounded-full bg-sky-400" />
              {t("field.legend.static")}
            </li>
            <li className="flex items-center gap-1.5">
              <span className="size-2.5 rounded-full bg-orange-400" />
              {t("field.legend.person")}
            </li>
            <li className="flex items-center gap-1.5">
              <span className="size-2.5 rounded-full border border-sky-400" />
              {t("field.legend.rings")}
            </li>
          </ul>
        )}
        {footer}
        {radio && <p className="text-[11px] text-zinc-600">{t("field.legend.speed")}</p>}
        <p className="text-xs text-zinc-500" data-testid="field-note">
          {note} {radio && `${t("field.radioNote")} `}
          {t("field.placeholder")}
        </p>
      </CardContent>
    </Card>
  )
}
