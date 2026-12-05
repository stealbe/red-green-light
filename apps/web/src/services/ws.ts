import { env } from "@/config/env"
import type { ServerEvent } from "@/types/contracts"

export type ConnectionStatus = "connecting" | "live" | "stale" | "disconnected" | "error"

const STALE_AFTER_MS = 45_000 // heartbeats arrive roughly every 15 s
const STALE_CHECK_MS = 5_000

/** Build the WebSocket URL from a configured path and the current origin (ws/wss). */
export function buildWsUrl(path: string, location: { protocol: string; host: string }): string {
  if (/^wss?:\/\//.test(path)) return path
  const scheme = location.protocol === "https:" ? "wss:" : "ws:"
  return `${scheme}//${location.host}${path.startsWith("/") ? path : `/${path}`}`
}

/** Exponential backoff 0.5 s .. 10 s with jitter (50-100 % of the base). */
export function reconnectDelayMs(attempt: number, random: () => number = Math.random): number {
  const base = Math.min(10_000, 500 * 2 ** attempt)
  return Math.round(base / 2 + (random() * base) / 2)
}

/** Parse one frame. Returns "unsupported" for another schema version, null for garbage. */
export function parseEvent(raw: string): ServerEvent | "unsupported" | null {
  let value: unknown
  try {
    value = JSON.parse(raw)
  } catch {
    return null
  }
  if (typeof value !== "object" || value === null) return null
  const event = value as Partial<ServerEvent>
  if (typeof event.type !== "string" || typeof event.sequence !== "number") return null
  if (event.schemaVersion !== 1) return "unsupported"
  return event as ServerEvent
}

export interface EventsConnection {
  /** Drop the socket and start over with a fresh snapshot (used after a sequence gap). */
  reconnect(): void
  close(): void
}

export interface ConnectHandlers {
  onEvent(event: ServerEvent): void
  onStatus(status: ConnectionStatus): void
}

/** How the dashboard receives events: the WebSocket client, or the landing-page simulator. */
export type Transport = (handlers: ConnectHandlers) => EventsConnection

export function connectEvents(handlers: ConnectHandlers): EventsConnection {
  let socket: WebSocket | null = null
  let attempt = 0
  let closed = false
  let retryTimer: ReturnType<typeof setTimeout> | undefined
  let lastMessageAt = 0

  const staleTimer = setInterval(() => {
    if (socket && Date.now() - lastMessageAt > STALE_AFTER_MS) {
      handlers.onStatus("stale")
      socket.close()
    }
  }, STALE_CHECK_MS)

  function scheduleRetry() {
    if (closed) return
    handlers.onStatus("disconnected")
    retryTimer = setTimeout(open, reconnectDelayMs(attempt))
    attempt += 1
  }

  function open() {
    if (closed) return
    handlers.onStatus("connecting")
    const ws = new WebSocket(buildWsUrl(env.wsUrl, window.location))
    socket = ws
    lastMessageAt = Date.now()

    ws.onmessage = (message: MessageEvent<string>) => {
      lastMessageAt = Date.now()
      const event = parseEvent(String(message.data))
      if (event === "unsupported") {
        closed = true // do not retry against an incompatible server
        handlers.onStatus("error")
        ws.close()
        return
      }
      if (event === null) return
      if (event.type === "system.snapshot") {
        attempt = 0
        handlers.onStatus("live")
      }
      handlers.onEvent(event)
    }
    ws.onclose = () => {
      if (socket === ws) socket = null
      scheduleRetry()
    }
    ws.onerror = () => ws.close()
  }

  open()

  return {
    reconnect() {
      socket?.close() // onclose schedules the retry with the normal backoff
    },
    close() {
      closed = true
      clearInterval(staleTimer)
      clearTimeout(retryTimer)
      socket?.close()
    },
  }
}
