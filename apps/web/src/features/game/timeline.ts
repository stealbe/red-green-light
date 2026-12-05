import type { GamePhase, MotionState } from "@/types/contracts"
import type { History, PhaseSpan, Sample } from "@/stores/reducer"

export const PHASE_COLOR: Record<GamePhase, string> = {
  idle: "#52525b",
  countdown: "#71717a",
  green: "#22c55e",
  red_grace: "#f59e0b",
  red: "#ef4444",
  finished: "#a1a1aa",
}

const LEVEL: Record<MotionState, number> = { move: 1, still: 0, unknown: -1 }
const BAND_HEIGHT = 3

export interface TimelineTrace {
  type: "scatter"
  mode: "lines+markers"
  name: string
  x: number[]
  y: number[]
  line: { shape: "hv"; width: number }
  marker: { size: number; symbol: string[]; color: string[] }
}

export interface TimelineShape {
  type: "rect" | "line"
  xref: "x"
  yref: "paper"
  x0: number
  x1: number
  y0: number
  y1: number
  fillcolor?: string
  opacity?: number
  line: { width: number; color?: string; dash?: string }
  layer: "below" | "above"
}

export interface TimelineModel {
  traces: TimelineTrace[]
  shapes: TimelineShape[]
  /** y positions and labels of the motion levels, one band per track. */
  ticks: { values: number[]; labels: string[] }
  hasData: boolean
}

const TRACK_COLORS = ["#60a5fa", "#f472b6", "#fbbf24", "#34d399"]

export function laneKey(sample: Sample): string {
  return sample.trackId ?? "zone"
}

/** Seconds on the x axis; a sample is "valid evidence" only when quality is valid. */
export function buildTimeline(
  history: History,
  nowMs: number | null,
  /** Axis label for a motion level (the UI passes the translated word). */
  motionLabel: (motion: MotionState) => string = (motion) => motion,
): TimelineModel {
  const lanes = [...new Set(history.samples.map(laneKey))].sort()
  const traces: TimelineTrace[] = lanes.map((lane, index) => {
    const samples = history.samples.filter((s) => laneKey(s) === lane)
    const base = index * BAND_HEIGHT
    const color = TRACK_COLORS[index % TRACK_COLORS.length]
    return {
      type: "scatter",
      mode: "lines+markers",
      name: lane,
      x: samples.map((s) => s.t / 1000),
      // Uncertain/unavailable quality is plotted as "unknown": it is not evidence of anything.
      y: samples.map((s) => base + LEVEL[s.quality === "valid" ? s.motion : "unknown"]),
      line: { shape: "hv", width: 1.5 },
      marker: {
        size: 6,
        symbol: samples.map((s) => (s.quality === "valid" ? "circle" : "x")),
        color: samples.map(() => color),
      },
    }
  })

  const lastSampleMs = history.samples.at(-1)?.t ?? 0
  const horizonMs = Math.max(nowMs ?? 0, lastSampleMs)
  const shapes: TimelineShape[] = history.spans.map((span: PhaseSpan) => ({
    type: "rect",
    xref: "x",
    yref: "paper",
    x0: span.startMs / 1000,
    x1: (span.endMs ?? Math.max(horizonMs, span.startMs)) / 1000,
    y0: 0,
    y1: 1,
    fillcolor: PHASE_COLOR[span.phase],
    opacity: 0.18,
    line: { width: 0 },
    layer: "below",
  }))
  for (const violation of history.violations) {
    shapes.push({
      type: "line",
      xref: "x",
      yref: "paper",
      x0: violation.t / 1000,
      x1: violation.t / 1000,
      y0: 0,
      y1: 1,
      line: { width: 2, color: "#f87171", dash: "dot" },
      layer: "above",
    })
  }

  const values: number[] = []
  const labels: string[] = []
  lanes.forEach((lane, index) => {
    for (const [motion, level] of Object.entries(LEVEL) as [MotionState, number][]) {
      values.push(index * BAND_HEIGHT + level)
      const word = motionLabel(motion)
      labels.push(lanes.length > 1 ? `${lane}: ${word}` : word)
    }
  })

  return { traces, shapes, ticks: { values, labels }, hasData: history.samples.length > 0 }
}
