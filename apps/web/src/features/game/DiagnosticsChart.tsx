import Plotly from "plotly.js-basic-dist-min"
import { useEffect, useMemo, useRef } from "react"
import { useT } from "@/i18n/useT"
import { useGameStore } from "@/stores/gameStore"
import { useSessionTime } from "./hooks"
import { buildTimeline } from "./timeline"

/** Lazy-loaded (Plotly is large): motion timeline with phase bands and violation markers. */
export default function DiagnosticsChart() {
  const t = useT()
  const history = useGameStore((s) => s.history)
  const sessionMs = useSessionTime()
  const ref = useRef<HTMLDivElement>(null)

  // Extend an open phase every 0.5 s only, so the chart is not redrawn at the UI tick rate.
  const horizon = sessionMs === null ? null : Math.floor(sessionMs / 500) * 500
  const model = useMemo(
    () => buildTimeline(history, horizon, (motion) => t(`motion.${motion}`)),
    [history, horizon, t],
  )
  const axisTitle = t("diag.axisTime")

  useEffect(() => {
    const element = ref.current
    if (!element) return
    void Plotly.react(
      element,
      model.traces as Plotly.Data[],
      {
        height: 260,
        margin: { l: 120, r: 16, t: 8, b: 40 },
        paper_bgcolor: "rgba(0,0,0,0)",
        plot_bgcolor: "rgba(0,0,0,0)",
        font: { color: "#d4d4d8", size: 11 },
        xaxis: { title: { text: axisTitle }, gridcolor: "#3f3f46", zeroline: false },
        yaxis: {
          tickvals: model.ticks.values,
          ticktext: model.ticks.labels,
          gridcolor: "#27272a",
          zeroline: false,
        },
        legend: { orientation: "h", y: 1.18 },
        shapes: model.shapes as Plotly.Layout["shapes"],
      },
      { displayModeBar: false, responsive: true },
    )
  }, [model, axisTitle])

  useEffect(() => {
    const element = ref.current
    return () => {
      if (element) Plotly.purge(element)
    }
  }, [])

  return <div ref={ref} data-testid="diagnostics-chart" className="w-full" />
}
