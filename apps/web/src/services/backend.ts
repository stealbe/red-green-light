import type {
  DatasetInfo,
  DeviceStatus,
  GameConfig,
  GameSnapshot,
  SourceMode,
  SourceStatus,
} from "@/types/contracts"

/**
 * Everything the dashboard needs from "the server". The HTTP client implements it for the local
 * backend; the landing page plugs in a browser-only simulator instead (src/demo), so the same
 * components work in both places.
 */
export interface Backend {
  start(roster?: string[]): Promise<GameSnapshot>
  stop(): Promise<GameSnapshot>
  reset(): Promise<GameSnapshot>
  finish(): Promise<GameSnapshot>
  getConfig(): Promise<GameConfig>
  setConfig(config: GameConfig): Promise<GameConfig>
  getDevice(): Promise<DeviceStatus>
  setVirtualLink(up: boolean): Promise<DeviceStatus>
  getDatasets(): Promise<DatasetInfo[]>
  /** The sources the server can open (a CSI source only if it was started with one). */
  getSourceModes(): Promise<SourceMode[]>
  selectSource(
    mode: SourceMode,
    target?: { scenarioId?: string; datasetId?: string },
  ): Promise<SourceStatus>
}

let current: Backend | null = null

export function getBackend(): Backend {
  if (current === null) throw new Error("No backend configured: call setBackend() at startup")
  return current
}

/** Chosen once at startup: the HTTP client (local app) or the in-browser simulator (landing). */
export function setBackend(backend: Backend): void {
  current = backend
}
