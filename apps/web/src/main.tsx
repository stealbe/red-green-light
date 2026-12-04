import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import "./index.css"
import { api } from "@/services/api"
import { setBackend } from "@/services/backend"
import App from "./App.tsx"

setBackend(api) // the local app talks to the local backend over HTTP

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
