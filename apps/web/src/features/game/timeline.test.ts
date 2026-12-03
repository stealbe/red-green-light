import { describe, expect, it } from "vitest"
import type { History } from "@/stores/reducer"
import { buildTimeline } from "./timeline"

const history: History = {
  samples: [
    { t: 0, motion: "still", quality: "valid", trackId: "track-a" },
    { t: 500, motion: "move", quality: "valid", trackId: "track-a" },
    { t: 500, motion: "move", quality: "uncertain", trackId: "track-b" },
    { t: 1000, motion: "still", quality: "valid", trackId: "track-b" },
  ],
  spans: [
    { phase: "countdown", startMs: 0, endMs: 1000 },
    { phase: "green", startMs: 1000, endMs: null },
  ],
  violations: [{ t: 4000, playerId: "1" }],
}

describe("buildTimeline", () => {
  it("draws one lane per track, in seconds, offset into separate bands", () => {
    const model = buildTimeline(history, 2000)
    expect(model.traces.map((t) => t.name)).toEqual(["track-a", "track-b"])
    const [a, b] = model.traces
    expect(a.x).toEqual([0, 0.5])
    expect(a.y).toEqual([0, 1]) // still, move in band 0
    expect(b.y).toEqual([3 - 1, 3 + 0]) // uncertain move -> unknown level, then still, in band 1
  })

  it("never plots low-quality motion as evidence", () => {
    const [, b] = buildTimeline(history, 2000).traces
    expect(b.marker.symbol).toEqual(["x", "circle"])
  })

  it("turns phase spans and violations into shapes; an open span reaches 'now'", () => {
    const { shapes } = buildTimeline(history, 2500)
    const rects = shapes.filter((s) => s.type === "rect")
    expect(rects.map((r) => [r.x0, r.x1])).toEqual([
      [0, 1],
      [1, 2.5],
    ])
    expect(rects[1].fillcolor).toBe("#22c55e")
    const line = shapes.find((s) => s.type === "line")
    expect(line).toMatchObject({ x0: 4, x1: 4 })
  })

  it("labels one band for a zone source and prefixes lanes otherwise", () => {
    const zone = buildTimeline(
      {
        samples: [{ t: 0, motion: "still", quality: "valid", trackId: null }],
        spans: [],
        violations: [],
      },
      null,
    )
    expect(zone.traces[0].name).toBe("zone")
    expect(zone.ticks.labels).toEqual(["move", "still", "unknown"])
    expect(buildTimeline(history, null).ticks.labels[0]).toBe("track-a: move")
  })

  it("reports an empty history", () => {
    const model = buildTimeline({ samples: [], spans: [], violations: [] }, null)
    expect(model.hasData).toBe(false)
    expect(model.traces).toEqual([])
  })
})
