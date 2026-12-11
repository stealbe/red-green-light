# Software architecture

## 1. Approach

A modular Python backend owns authoritative game state. React is a client, not a second game engine. In-process typed events and bounded queues are enough for the local prototype. No database, Redis, broker or microservices are required for B. A separate RF compute process is an optional adapter if Sionna workloads cannot run within the API process budget.

```mermaid
flowchart LR
  RF[RF simulation / CSI replay / physical CSI] --> CA[CSI adapter]
  CA --> SP[Signal processor]
  SP --> MD[Motion detector]
  SP --> PT[Localizer / tracker A]
  MD --> CO[Session coordinator]
  PT --> CO
  MOCK[Mock observations] --> CO
  CO --> GE[Game engine]
  GE --> EB[Event publisher]
  UI[React dashboard / 3D A] --> API[FastAPI REST]
  API --> CO
  EB --> WS[WebSocket gateway]
  WS --> UI
  EB --> HC[Hardware controller A]
  CA --> VA[Validation / diagnostics]
  MD --> VA
  PT --> VA
  GT[Ground truth] --> VA
  EB --> VA
```

Ground truth never enters the CSI detector or scoring path as measured evidence. A mock source may generate observations from scripted truth only in explicitly labelled mock mode. Wokwi simulates controller behavior, not RF propagation.

## 2. Repository

Keep the existing monorepo and two long-lived branches (`dev`, `main`). Proposed layout (new folders may be introduced when used):

```text
apps/
  web/src/
    app/                 # routing and bootstrap
    pages/               # dashboard, simulation, diagnostics, settings
    components/ui/       # shadcn components
    features/game/
    features/simulation/
    features/diagnostics/
    features/device/
    services/            # REST and WS clients
    stores/              # Zustand projections
    types/               # wire contracts
    config/
  backend/
    main.py              # retain current entry point
    config.py
    api/
    ws/
    services/            # coordinator, event bus, lifecycle
    providers/           # mock, replay, RF/physical adapters
    adapters/            # controller and optional remote RF
    tests/
    pyproject.toml
core/
  pyproject.toml
  src/rlgl_core/
    contracts/
    game/
    csi/
    detection/
    tracking/
    events/
  tests/
simulation/
  rf/
  scenarios/
  datasets/
firmware/
  esp32/
  wokwi/
validation/
  scenarios/
  metrics/
  reports/
design/                 # CAD of the physical device (see design/README.md)
  fusion/               # Fusion 360 model (source of truth), component sources
  blender/              # scripts that produced the library-part meshes and renders
  print/                # printable STL, assembly STEP and PRINT_GUIDE.md
engineering/            # reserved for engineering notes and analyses; CAD and print files are NOT here
assets/
docs/
scripts/
.github/workflows/ci.yml
```

The current empty `core/game`, `core/csi`, `core/detection`, `core/tracking` placeholders can be moved under `core/src/rlgl_core/` before implementation. Do not keep two copies of Python modules. Package distribution name `rlgl-core`, import namespace `rlgl_core`; use a build backend such as hatchling and declare Python >=3.12,<3.13 initially. From `apps/backend`, after creating a valid core package, use `uv add --editable ../../core`. Commit the updated backend lock. CI must check core source as well as backend and run core tests; see validation.md. Do not modify sys.path. Keep heavy RF dependencies in a separate simulation environment or optional package, not the default API install.

The enclosure (CAD, printable STL, print and assembly guide) lives in `design/`; its status and the open items are in [design/README.md](../design/README.md). `engineering/` has no content yet and holds no CAD.

## 3. Dependency rules

| Module | May depend on | Must not depend on |
|---|---|---|
| contracts | standard library, Pydantic | FastAPI, hardware, UI |
| game | contracts, injected clock/randomness | CSI implementations, HTTP, WebSocket, GPU |
| csi/detection/tracking | contracts, numerical libraries | UI, game scoring |
| backend services | core, provider/controller ports | UI implementation |
| adapters/providers | contracts, external SDKs | direct mutation of game state |
| frontend | versioned wire contracts | Python internals |
| validation | contracts, exported events, truth | modifying game outcomes |

## 4. Runtime and ownership

FastAPI lifespan creates one coordinator, one authoritative active session, source tasks and publisher. Start with a single Uvicorn worker; multiple workers would create divergent in-memory state. Serialize mutations through the coordinator (one lock or command queue), release locks before I/O. Use monotonic time for live deadlines; UTC timestamps for external reporting. CPU/GPU RF work must not block the event loop. Bound observation queues; when overloaded report dropped data and invalidate affected observations rather than silently claiming STILL. Controller and diagnostics failures are isolated from the game. Source failure during a round triggers a safe pause/abort policy (game-engine.md).

**Local-only delivery (project decision).** The whole system (backend, dashboard, simulation, virtual controller, tests) runs on the presenter's own machine; nothing is deployed to a server. The only externally hosted artifact is the static project landing page. It may embed a **client-side demonstration** (planned): an interactive, purely visual illustration of how the project works that runs entirely in the visitor's browser on simulated data. It has no backend, API, WebSocket or server-side game state, and it is labelled as a simulation (it does not demonstrate real Wi-Fi sensing). Consequences: the backend binds to loopback (`APP_HOST=127.0.0.1`, the default) and must not be exposed to a network; CORS allows only the local dev origin; no application authentication, HTTPS/WSS or multi-room support is planned; the Vite proxy (`/api`, `/ws`) is how the browser reaches the backend. One local instance runs one active round.

## 5. Ownership

Software Engineer: package structure, API, coordinator, game, frontend, visualization integration, controller and firmware. Team Lead / Systems & RF: game design approval, RF algorithms, system-level decisions and hardware compatibility. QA & Data Visualization: scenarios, metrics, diagnostic views and independent validation. Mechanical & 3D Designer: scene geometry, model scale, assets and enclosure/PCB cooperation. Shared contracts require review by affected owners.
