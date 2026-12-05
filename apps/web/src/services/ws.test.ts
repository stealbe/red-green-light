import { describe, expect, it } from "vitest"
import { buildWsUrl, parseEvent, reconnectDelayMs } from "./ws"

describe("buildWsUrl", () => {
  it("uses ws for http and wss for https, from the current origin", () => {
    expect(buildWsUrl("/ws/events", { protocol: "http:", host: "localhost:5173" })).toBe(
      "ws://localhost:5173/ws/events",
    )
    expect(buildWsUrl("/ws/events", { protocol: "https:", host: "rlgl.example" })).toBe(
      "wss://rlgl.example/ws/events",
    )
  })

  it("normalizes a relative path and keeps absolute ws URLs", () => {
    expect(buildWsUrl("ws/events", { protocol: "http:", host: "h" })).toBe("ws://h/ws/events")
    expect(buildWsUrl("wss://other/ws", { protocol: "http:", host: "h" })).toBe("wss://other/ws")
  })
})

describe("reconnectDelayMs", () => {
  it("grows exponentially, is capped at 10 s and stays within 50-100 % jitter", () => {
    expect(reconnectDelayMs(0, () => 1)).toBe(500)
    expect(reconnectDelayMs(0, () => 0)).toBe(250)
    expect(reconnectDelayMs(2, () => 1)).toBe(2000)
    expect(reconnectDelayMs(10, () => 1)).toBe(10_000)
    expect(reconnectDelayMs(50, () => 0)).toBe(5000)
  })
})

describe("parseEvent", () => {
  it("accepts a valid v1 envelope", () => {
    const event = parseEvent(JSON.stringify({ schemaVersion: 1, type: "game.state", sequence: 3 }))
    expect(event).toMatchObject({ type: "game.state", sequence: 3 })
  })

  it("flags an unsupported schema version and rejects garbage", () => {
    expect(parseEvent(JSON.stringify({ schemaVersion: 2, type: "x", sequence: 1 }))).toBe(
      "unsupported",
    )
    expect(parseEvent("not json")).toBeNull()
    expect(parseEvent(JSON.stringify({ type: "x" }))).toBeNull()
    expect(parseEvent("42")).toBeNull()
  })
})
