import { useEffect, useState } from "react"
import type { Transport } from "@/services/ws"
import { useGameStore } from "@/stores/gameStore"

/** Connect to /ws/events for the lifetime of the component; reconnect on sequence gaps. */
export function useRealtime(transport: Transport): void {
  useEffect(() => {
    const store = useGameStore.getState()
    const connection = transport({
      onStatus: (status) => {
        store.setConnection(status)
        if (status === "live") {
          void store.loadConfig()
          void store.loadDatasets()
          void store.loadSourceModes()
          void store.loadDevice()
        }
      },
      onEvent: (event) => {
        if (useGameStore.getState().applyEvent(event)) connection.reconnect()
      },
    })
    return () => connection.close()
  }, [transport])
}

/**
 * Approximate session time: the last authoritative value plus local time since it arrived.
 * Display only; the backend remains the single source of truth for game decisions.
 */
export function useSessionTime(): number | null {
  const game = useGameStore((s) => s.game)
  const receivedAt = useGameStore((s) => s.gameReceivedAtMs)
  const [now, setNow] = useState(0)

  const running = game?.phase !== undefined && !["idle", "finished"].includes(game.phase)
  useEffect(() => {
    if (!running) return
    const id = setInterval(() => setNow(performance.now()), 100)
    return () => clearInterval(id)
  }, [running])

  if (!game || game.sessionTimeMs === null) return null
  if (!running) return game.sessionTimeMs
  return game.sessionTimeMs + Math.max(0, now - receivedAt)
}
