import react from "@vitejs/plugin-react"
import tailwindcss from "@tailwindcss/vite"
import path from "node:path"
import { defineConfig } from "vite"

// Static landing page with an in-browser demo (GitHub Pages). It has no backend: the simulator
// in src/demo replaces the HTTP API and the WebSocket. Set LANDING_BASE for another sub-path.
export default defineConfig({
  root: path.resolve(import.meta.dirname, "landing"),
  base: process.env.LANDING_BASE ?? "/red-green-light/",
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { "@": path.resolve(import.meta.dirname, "./src") },
  },
  build: {
    outDir: path.resolve(import.meta.dirname, "dist-landing"),
    emptyOutDir: true,
    // Plotly and three are lazy chunks (diagnostics / 3D view); the page shell stays small.
    chunkSizeWarningLimit: 1300,
  },
  server: {
    port: 5174,
    strictPort: true,
    // The demo bundles simulation/scenarios from the repository root.
    fs: { allow: [path.resolve(import.meta.dirname, "../..")] },
  },
})
