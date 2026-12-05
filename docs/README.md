# Software architecture — Stage 2

Status: proposed technical specification (v0.1). The team has not yet approved the new contracts or game rules. This folder is the implementation-facing companion to the [team checklist](https://docs.google.com/document/d/1GZGpUsNDibNgP6P7r6KLPqVZDjh6qMYACkw-PxjvfwI/edit?tab=t.0), not a replacement for it.

| Document | Purpose |
|---|---|
| [architecture.md](architecture.md) | Modules, dependencies, runtime and repository |
| [game-engine.md](game-engine.md) | Game state, timing, A/B rules |
| [data-contracts.md](data-contracts.md) | CSI boundary, observations, tracking, ground truth |
| [api.md](api.md) | REST endpoints and errors |
| [websocket.md](websocket.md) | Realtime protocol, sequencing and reconnect |
| [simulation.md](simulation.md) | Mock, synthetic RF, replay and physical modes |
| [hardware.md](hardware.md) | Virtual controller, Wokwi and physical adapter |
| [validation.md](validation.md) | Tests, metrics and acceptance |
| [implementation.md](implementation.md) | Work order, ownership, decisions and stage exit |

## Requirements baseline

The team document specifies a shared game engine; B is the minimal single-participant or zone-motion build, with calibration, MOVE/STILL/UNKNOWN, automatic GREEN/RED and manual finish allowed. A adds 2–4 participants, experimental individual tracking and positioning, 3D visualization and ESP32 indication/audio. Both support diagnostics. The system runs entirely on the local machine (no hosted backend). The only hosted artifact is the static project landing page, which embeds a planned client-side demonstration (runs in the browser on simulated data, no server) so visitors can see how the project works; physical hardware is optional. Synthetic or mocked data does not establish real-world sensing accuracy.

Everything more specific in these documents (routes, field names, defaults, timing, policies, deployment topology) is a proposal unless explicitly marked as a team requirement. Open decisions are tracked in implementation.md. Examples are illustrative, not captured measurements.
