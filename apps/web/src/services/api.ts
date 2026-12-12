import { env } from "@/config/env"
import type {
  ApiErrorBody,
  GameConfig,
  DatasetInfo,
  DeviceStatus,
  GameSnapshot,
  SourceMode,
  SourceStatus,
} from "@/types/contracts"

export class ApiError extends Error {
  readonly status: number
  readonly code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.name = "ApiError"
    this.status = status
    this.code = code
  }
}

function isErrorBody(value: unknown): value is ApiErrorBody {
  return (
    typeof value === "object" &&
    value !== null &&
    "error" in value &&
    typeof (value as ApiErrorBody).error?.code === "string"
  )
}

async function request<T>(method: "GET" | "POST", path: string, body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${env.apiUrl}${path}`, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "Cannot reach the server.")
  }
  const payload: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    if (isErrorBody(payload)) {
      throw new ApiError(response.status, payload.error.code, payload.error.message)
    }
    throw new ApiError(response.status, `HTTP_${response.status}`, response.statusText)
  }
  return payload as T
}

export const api = {
  getGame: () => request<GameSnapshot>("GET", "/game"),
  start: (roster?: string[]) =>
    request<GameSnapshot>(
      "POST",
      "/game/start",
      roster && roster.length > 0 ? { players: roster.map((id) => ({ id })) } : undefined,
    ),
  stop: () => request<GameSnapshot>("POST", "/game/stop"),
  reset: () => request<GameSnapshot>("POST", "/game/reset"),
  finish: () => request<GameSnapshot>("POST", "/game/finish"),
  getConfig: () => request<GameConfig>("GET", "/config"),
  setConfig: (config: GameConfig) => request<GameConfig>("POST", "/config", config),
  getDevice: () => request<DeviceStatus>("GET", "/device"),
  setVirtualLink: (up: boolean) => request<DeviceStatus>("POST", "/device/virtual/link", { up }),
  getDatasets: () => request<DatasetInfo[]>("GET", "/source/datasets"),
  getSourceModes: () => request<SourceMode[]>("GET", "/source/modes"),
  selectSource: (mode: SourceMode, target: { scenarioId?: string; datasetId?: string } = {}) =>
    request<SourceStatus>("POST", "/source", { mode, ...target }),
}
