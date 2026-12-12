import { create } from "zustand"
import { ApiError } from "@/services/api"
import { getBackend } from "@/services/backend"
import type { ConnectionStatus } from "@/services/ws"
import type {
  DatasetInfo,
  DeviceStatus,
  GameConfig,
  GameMode,
  GameSnapshot,
  ServerEvent,
  SourceMode,
} from "@/types/contracts"
import {
  initialStreamState,
  reduceEvent,
  reduceRestSnapshot,
  type ErrorInfo,
  type StreamState,
} from "./reducer"

interface GameStore extends StreamState {
  connection: ConnectionStatus
  config: GameConfig | null
  datasets: DatasetInfo[]
  /** The sources the server can open; mock and replay until it has said otherwise. */
  sourceModes: SourceMode[]
  busy: boolean
  commandError: ErrorInfo | null

  setConnection(status: ConnectionStatus): void
  /** Returns true when a sequence gap requires reconnecting. */
  applyEvent(event: ServerEvent): boolean
  loadConfig(): Promise<void>
  loadDatasets(): Promise<void>
  loadSourceModes(): Promise<void>
  loadDevice(): Promise<void>
  setLink(up: boolean): Promise<void>
  start(): Promise<void>
  stop(): Promise<void>
  reset(): Promise<void>
  finish(): Promise<void>
  /** Save a partial config change (IDLE only; the server validates the result). */
  saveConfig(change: Partial<GameConfig>): Promise<void>
  setMode(mode: GameMode): Promise<void>
  setPlayerCount(count: number): Promise<void>
  /** Select a source: a mock scenario id or a replay dataset id. */
  setSource(mode: SourceMode, id?: string): Promise<void>
  applyRecommended(datasetId: string): Promise<void>
  dismissError(): void
}

/** The API error code selects the translated text; the raw message is kept as a fallback. */
function messageOf(error: unknown): ErrorInfo {
  if (error instanceof ApiError) return { code: error.code, message: error.message }
  return { code: "unknown", message: error instanceof Error ? error.message : "Unknown error" }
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

  /**
   * The answer to a request is a snapshot taken when the server handled it, and the server may
   * change the device a moment later (a reconnect after "restore link"). That change reaches us as a
   * device.updated event, which can overtake the answer on a busy machine; the older answer must
   * never overwrite it, or the panel stays on the old state until the device changes again.
   */
  // Requests can also overlap: their answers may come back in any order. Each request is numbered
  // when it is sent; an answer is shown only if no newer answer is shown already.
  let linkChanges: Promise<unknown> = Promise.resolve()
  let sourceModeRequests = 0
  let deviceRequests = 0
  let shownRequest = 0
  let shownAnswer: DeviceStatus | null = null

  /** Numbers a request and notes what was shown when it was made (not when it is sent). */
  function deviceTicket() {
    return { ticket: ++deviceRequests, before: get().device }
  }

  async function deviceRequest(
    send: () => Promise<DeviceStatus>,
    { ticket, before } = deviceTicket(),
  ): Promise<void> {
    const answer = await send()
    if (ticket < shownRequest) return // a newer request's answer is already on screen
    const now = get().device
    // changed since the request was sent, and not by an answer of ours: a device.updated event
    if (now !== before && now !== shownAnswer) return
    shownRequest = ticket
    shownAnswer = answer
    set({ device: answer, deviceReceivedAtMs: performance.now() })
  }

  async function updateConfig(change: Partial<GameConfig>): Promise<void> {
    const current = get().config
    if (!current) return
    await command(async () => {
      const next = { ...current, ...change }
      if (next.gameMode === "A" && next.playerCount < 2) next.playerCount = 2
      if (next.gameMode === "B" && next.playerCount > 1) next.playerCount = 1
      set({ config: await getBackend().setConfig(next) })
    })
  }

  return {
    ...initialStreamState,
    connection: "connecting",
    config: null,
    datasets: [],
    sourceModes: ["mock", "replay"],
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
        set({ config: await getBackend().getConfig() })
      } catch (error) {
        set({ commandError: messageOf(error) })
      }
    },

    async loadDevice() {
      try {
        await deviceRequest(() => getBackend().getDevice())
      } catch {
        // No controller configured (404): the panel simply stays empty.
      }
    },

    // One link change at a time: the next is sent only after the previous one was answered, so the
    // server applies them in the order they were made and the last answer is the server's state.
    setLink: (up) =>
      command(() => {
        const made = deviceTicket()
        const run = linkChanges.then(() =>
          deviceRequest(() => getBackend().setVirtualLink(up), made),
        )
        linkChanges = run.catch(() => undefined)
        return run
      }),

    async loadSourceModes() {
      const ticket = ++sourceModeRequests
      let modes: SourceMode[]
      try {
        modes = await getBackend().getSourceModes()
      } catch {
        modes = ["mock", "replay"] // an older server without /source/modes
      }
      if (ticket === sourceModeRequests) set({ sourceModes: modes }) // a newer request decides
    },

    async loadDatasets() {
      try {
        set({ datasets: await getBackend().getDatasets() })
      } catch (error) {
        set({ commandError: messageOf(error) })
      }
    },

    start: () => command(() => getBackend().start()),
    stop: () => command(() => getBackend().stop()),
    reset: async () => {
      await command(() => getBackend().reset())
      await get().loadConfig()
    },
    finish: () => command(() => getBackend().finish()),
    saveConfig: (change) => updateConfig(change),
    setMode: (gameMode) => updateConfig({ gameMode }),
    setPlayerCount: (playerCount) => updateConfig({ playerCount }),
    setSource: async (mode, id) => {
      await command(async () => {
        const target = mode === "replay" ? { datasetId: id } : { scenarioId: id }
        set({ source: await getBackend().selectSource(mode, target) })
      })
      await get().loadConfig() // the source mode is part of the effective config
    },
    applyRecommended: async (datasetId) => {
      const dataset = get().datasets.find((d) => d.datasetId === datasetId)
      if (!dataset) return
      await updateConfig({
        ...(dataset.recommendedConfig as Partial<GameConfig>),
        gameMode: dataset.gameMode,
      })
    },
    dismissError: () => set({ commandError: null, error: null }),
  }
})
