export const REPO_URL = "https://github.com/stealbe/red-green-light"

export const PIPELINE = [
  {
    title: "Radio channel",
    text: "A Wi-Fi link is constantly measured. People moving through it change the channel state (CSI).",
  },
  {
    title: "Motion detection",
    text: "Signal processing turns that into one of three states: MOVE, STILL or UNKNOWN when it cannot tell.",
  },
  {
    title: "Game engine",
    text: "Phases, timers, a grace period after RED, violations and the winner. UNKNOWN never punishes anyone.",
  },
  {
    title: "Dashboard & signal",
    text: "A host dashboard, a 3D field and an ESP32 traffic light show what is happening, with no cameras.",
  },
]

export const BUILDS = [
  {
    name: "Build B",
    tagline: "Minimal prototype",
    points: [
      "One participant, or motion in a zone",
      "Calibration, MOVE / STILL / UNKNOWN",
      "Automatic GREEN / RED, host confirms the finish",
      "Needs only a CSI-capable router and a packet source",
    ],
  },
  {
    name: "Build A",
    tagline: "Full interactive game",
    points: [
      "2–4 participants with session-local IDs",
      "Experimental tracking, positions and zones",
      "3D visualization of the field",
      "ESP32 traffic light with light and sound",
    ],
  },
]

export const STACK = [
  ["Game engine", "Python 3.12, Pydantic (reference); TypeScript port in this demo"],
  ["Backend", "FastAPI, REST + WebSocket, event bus, source providers"],
  ["Frontend", "React, TypeScript, Vite, Tailwind, shadcn/ui, Zustand"],
  ["Visualization", "Three.js / React Three Fiber, Plotly"],
  ["Firmware", "C++ protocol core (host-tested), ESP32 + Wokwi project"],
  ["Quality", "pytest, Vitest, Playwright, GitHub Actions, golden-trace conformance"],
]

export const TEAM = [
  ["Software Engineer", "Core, game logic, web interface, 3D, integration"],
  [
    "Team Lead / Systems & RF Engineer",
    "Game design, Wi-Fi sensing research, detection algorithms",
  ],
  [
    "QA & Data Visualization Engineer",
    "Test scenarios, accuracy and latency analysis, diagnostics",
  ],
  ["Mechanical & 3D Designer", "Enclosure, PCB, 3D models of the play area"],
]

export const LOCAL_RUN = `git clone ${REPO_URL}.git
cd red-green-light
git switch dev
.\\scripts\\setup.ps1
.\\scripts\\dev.ps1     # http://localhost:5173`
