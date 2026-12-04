import react from "@vitejs/plugin-react"
import { createLogger } from "vite"
import { defineConfig } from "vitest/config"
import path from "node:path"
import tailwindcss from "@tailwindcss/vite"

// A browser tab that reloads or closes mid-WebSocket makes the dev proxy log a stack trace
// (ECONNABORTED/ECONNRESET/EPIPE). It is harmless and only buries real problems, so it is
// dropped. ECONNREFUSED (backend not running) is deliberately still shown.
const logger = createLogger()
const logError = logger.error
logger.error = (msg, options) => {
  if (msg.includes("ws proxy") && /ECONNABORTED|ECONNRESET|EPIPE/.test(msg)) return
  logError(msg, options)
}

// The backend the dev proxy talks to; the e2e suite points it at its own backend instance.
const backendPort = process.env.RLGL_BACKEND_PORT ?? "8000"

// https://vite.dev/config/
export default defineConfig({
  customLogger: logger,
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@": path.resolve(import.meta.dirname, "./src"),
    },
  },
  build: {
    // Plotly and three are lazy-loaded chunks (diagnostics / 3D view); the app shell stays small.
    chunkSizeWarningLimit: 1300,
  },
  test: {
    include: ["src/**/*.test.ts"],
    environment: "node",
  },
  server: {
    port: Number(process.env.RLGL_WEB_PORT ?? 5173),
    strictPort: true,
    proxy: {
      "/api": {
        target: `http://127.0.0.1:${backendPort}`,
        changeOrigin: true,
      },
      "/ws": {
        target: `ws://127.0.0.1:${backendPort}`,
        ws: true,
        changeOrigin: true,
      },
    },
  },
})
