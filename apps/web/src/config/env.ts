export const env = {
  appName: import.meta.env.VITE_APP_NAME || "RED LIGHT / GREEN LIGHT",
  appVersion: import.meta.env.VITE_APP_VERSION || "0.1.0",
  apiUrl: import.meta.env.VITE_API_URL || "/api",
  wsUrl: import.meta.env.VITE_WS_URL || "/ws/events",
} as const
