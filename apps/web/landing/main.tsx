import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import "@/index.css"
import { DemoServer } from "@/demo/server"
import { LandingApp } from "@/landing/LandingApp"
import { setBackend } from "@/services/backend"

// The whole "backend" lives in this page: no HTTP, no WebSocket, nothing leaves the browser.
const demo = new DemoServer()
setBackend(demo)

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <LandingApp demo={demo} />
  </StrictMode>,
)
