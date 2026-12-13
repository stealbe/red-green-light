import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import "@/index.css"
import { DemoServer } from "@/demo/server"
import { DEMO_CONFIG } from "@/demo/validate"
import { fieldQuality } from "@/features/game/quality"
import { LandingApp } from "@/landing/LandingApp"
import { setBackend } from "@/services/backend"

// The whole "backend" lives in this page: no HTTP, no WebSocket, nothing leaves the browser.
// The landing always shows build A: two players, each with their own radio link and a position.
const demo = new DemoServer({ config: { ...DEMO_CONFIG, gameMode: "A", playerCount: 2 } })
setBackend(demo)
// The simulator's 3D field starts off: the game, the radio channel and the controls work without
// it, and a visitor who wants the picture turns it on (the choice is remembered).
fieldQuality.setDefault(() => "off")

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <LandingApp demo={demo} />
  </StrictMode>,
)
