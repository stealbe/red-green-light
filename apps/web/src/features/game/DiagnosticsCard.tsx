import { lazy, Suspense } from "react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { useT } from "@/i18n/useT"
import { useGameStore } from "@/stores/gameStore"
import { PHASE_COLOR } from "./timeline"

const DiagnosticsChart = lazy(() => import("./DiagnosticsChart"))

const LEGEND = ["countdown", "green", "red_grace", "red"] as const

export function DiagnosticsCard() {
  const t = useT()
  const hasData = useGameStore((s) => s.history.samples.length > 0)
  const source = useGameStore((s) => s.source)

  return (
    <Card className="md:col-span-2">
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center justify-between gap-2">
          {t("diag.title")}
          <span className="text-xs font-normal text-zinc-500">
            {t("diag.meta", { mode: source ? t(`source.mode.${source.mode}`) : "—" })} ·{" "}
            {t("diag.notRawCsi")}
          </span>
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-2">
        <div className="flex flex-wrap gap-3 text-xs text-zinc-400">
          {LEGEND.map((phase) => (
            <span key={phase} className="flex items-center gap-1">
              <span className="size-3 rounded-sm" style={{ background: PHASE_COLOR[phase] }} />
              {t(`diag.phase.${phase}`)}
            </span>
          ))}
          <span>{t("diag.unknownMark")}</span>
          <span className="text-red-300">{t("diag.violationMark")}</span>
        </div>
        {hasData ? (
          <Suspense fallback={<p className="text-sm text-zinc-500">{t("diag.loading")}</p>}>
            <DiagnosticsChart />
          </Suspense>
        ) : (
          <p className="text-sm text-zinc-500">{t("diag.empty")}</p>
        )}
      </CardContent>
    </Card>
  )
}
