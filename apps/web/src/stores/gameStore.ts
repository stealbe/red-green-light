import { create } from "zustand"
import { ApiError, api } from "@/services/api"
import type { ConnectionStatus } from "@/services/ws"
import type { GameConfig, GameMode, GameSnapshot, ServerEvent } from "@/types/contracts"
import { initialStreamState, reduceEvent, reduceRestSnapshot, type StreamState } from "./reducer"

interface GameStore extends StreamState {
  connection: ConnectionStatus
  config: GameConfig | null
  busy: boolean
  commandError: string | null

  setConnection(status: ConnectionStatus): void
  /** Returns true when a sequence gap requires reconnecting. */
  applyEvent(event: ServerEvent): boolean
  loadConfig(): Promise<void>
  start(): Promise<void>
  stop(): Promise<void>
  reset(): Promise<void>
  finish(): Promise<void>
  setMode(mode: GameMode): Promise<void>
  setPlayerCount(count: number): Promise<void>
  setScenario(scenarioId: string): Promise<void>
  dismissError(): void
}

function messageOf(error: unknown): string {
  return error instanceof ApiError || error instanceof Error ? error.message : "Unknown error"
}

export const useGameStore = create<GameStore>((set, get) => {
  /** Run a command; the host's controls stay authoritative only after the backend accepts it. */
  async function command(run: () => Promise<GameSnapshot | void>): Promise<void> {
    set({ busy: true, commandError: null })
    try {
      const snapshot = await run()
      if (snapshot) {
        set((state) => reduceRestSnapshot(state, snapshot, performance.now()))
      }
    } catch (error) {
      set({ commandError: messageOf(error) })
    } finally {
      set({ busy: false })
    }
  }

  async function updateConfig(change: Partial<GameConfig>): Promise<void> {
    const current = get().config
    if (!current) return
    await command(async () => {
      const next = { ...current, ...change }
      if (next.gameMode === "A" && next.playerCount < 2) next.playerCount = 2
      if (next.gameMode === "B" && next.playerCount > 1) next.playerCount = 1
      set({ config: await api.setConfig(next) })
    })
  }

  return {
    ...initialStreamState,
    connection: "connecting",
    config: null,
    busy: false,
    commandError: null,

    setConnection: (connection) => set({ connection }),

    applyEvent(event) {
      const { state, resync } = reduceEvent(get(), event, performance.now())
      set(state)
      return resync
    },

    async loadConfig() {
      try {
        set({ config: await api.getConfig() })
      } catch (error) {
        set({ commandError: messageOf(error) })
      }
    },

    start: () => command(() => api.start()),
    stop: () => command(() => api.stop()),
    reset: async () => {
      await command(() => api.reset())
      await get().loadConfig()
    },
    finish: () => command(() => api.finish()),
    setMode: (gameMode) => updateConfig({ gameMode }),
    setPlayerCount: (playerCount) => updateConfig({ playerCount }),
    setScenario: (scenarioId) =>
      command(async () => {
        set({ source: await api.selectSource("mock", scenarioId) })
      }),
    dismissError: () => set({ commandError: null, error: null }),
  }
})
