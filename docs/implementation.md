# Stage 2 implementation plan and decision register

Status: draft for team review. Requirements source: shared team checklist linked in README.md. Do not modify that approved document without team agreement.

## Work order

| Order | Task | Deliverable | Owner |
|---|---|---|---|
| 1 | Review architecture and dependencies | architecture.md approved | Software + Team Lead |
| 2 | Freeze A/B game rules and state transitions | game-engine.md approved | Team Lead + Software |
| 3 | Agree observation, CSI, tracking and truth boundaries | data-contracts.md reviewed | RF + Software + QA |
| 4 | Agree scene coordinates and asset manifest | scene convention, dimensions, zones | 3D + RF + Software |
| 5 | Freeze REST/WS and failure semantics | api.md, websocket.md | Software + QA |
| 6 | Agree simulation/source lifecycle and controller ports | simulation.md, hardware.md | Software + RF |
| 7 | Agree evaluation plan | validation.md | QA + RF + Software |
| 8 | Package skeleton and CI extension | rlgl_core importable, current tests green | Software |
| 9 | Contract models and interface tests | Pydantic schemas, Protocols, fixtures | Software + module owners |
| 10 | Review and commit | dev branch, documented open decisions | Software + Team Lead |

## Decisions to confirm before implementation

| ID | Proposed / unresolved decision | Owner | Blocks |
|---|---|---|---|
| D01 | Timing defaults, grace duration, random phases | Team Lead | game tests |
| D02 | B red violation ends round; manual finish only GREEN | Team Lead | B behavior |
| D03 | A first valid finish wins; elimination/tie/roster policy | Team Lead + RF | A behavior |
| D04 | UNKNOWN never penalizes; prolonged loss aborts; freshness/lateness budget | Team Lead + RF + QA | scoring and latency |
| D05 | Actual CSI tensor, metadata, calibration, sampling and transport | RF | RF adapter |
| D06 | Quality interpretation, association, track continuity and localization capability | RF + QA | A tracking |
| D07 | Coordinate frame, field sizes, zone/GLB manifest | 3D + RF | 3D and finish |
| D08 | Truth alignment, metric denominators and acceptance thresholds | QA + RF | validation claims |
| D09 | Controller transport, hardware substitutions and physical compatibility | Software + RF + 3D | Wokwi/physical |
| D10 | ~~Deployment access, host authorization~~ Closed: local-only, no hosted backend, no authentication; only a static landing page with a client-side demo is hosted | Software + Team Lead | — |
| D11 | Package layout, event schema v1, REST paths, WS ordering | Software + team | integration |

All decisions currently proposed or unresolved; approval is not implied by this file. Record decision, date, reviewer and affected documents after agreement. Unresolved RF fields do not block mock-based B development if normalized observation contract is agreed. Do not promise physical feasibility or A individual tracking until validated.

## Stage 2 checklist

- [ ] Internal frontend/backend/core module layout reviewed.
- [ ] Game phase/state/config contracts reviewed.
- [ ] CSI metadata boundary and observation/tracking contracts reviewed.
- [ ] REST and WebSocket protocol reviewed.
- [ ] A/B capability and mock/simulation/replay/physical distinctions reviewed.
- [ ] Controller ports and validation plan reviewed.
- [ ] Core package skeleton created and imported by backend without sys.path hacks.
- [ ] Contract models and minimal validation tests implemented.
- [ ] CI updated for core and all checks green.
- [ ] Documentation committed to dev; open decisions assigned.

Suggested commits: `docs: define software architecture and integration contracts`, `chore: package shared core modules`, `feat: add shared domain contracts`, `test: validate shared contracts`.

## Stage 3 progress (Software Engineer)

| Item | Status |
|---|---|
| Game engine A/B (phases, rules, watchdog, events) + core tests | done |
| Coordinator (single writer, dedupe by sequence, source consumer, ordered event bus) | done |
| Mock source (continuous VALID observations; scenarios `still`, `move`, `unknown`, `finish`) | done |
| REST `/api/*` per api.md, error envelope | done |
| WebSocket `/ws/events` (snapshot first, ordered events, heartbeat, slow-client drop) | done |
| Frontend dashboard (A/B), Zustand store, REST/WS client | done |
| Observation replay source (isolated provider, scripted scenarios, dataset API) | done |
| Hardware controller: DeviceSupervisor + VirtualController + JSON-lines transport, `device.updated` | done |
| Firmware protocol core (host-tested), ESP32/Wokwi project | core done; ESP32/Wokwi build UNVERIFIED |
| Web: virtual device card, timing editor, Plotly motion timeline, provisional 3D field view | done |
| Playwright e2e (CI job) | done |
| 3D scene manifest (D07), real RF/physical adapters, track association policy (D06) | blocked on other owners |
| TypeScript port of the game engine, tied to the Python engine by golden traces (`simulation/golden`, regenerated and checked in CI) | done |
| In-browser simulator (coordinator + mock/replay sources + virtual controller) behind the same Backend/Transport contracts as the HTTP API/WebSocket | done |
| Static landing page with the client-side demo, GitHub Pages workflow (`pages.yml`), landing e2e (static build, no backend, no outgoing requests) | done; first Pages deployment UNVERIFIED (needs Settings → Pages → Source: GitHub Actions) |
| Ukrainian interface (default) + English switch, typed message dictionaries | done |
| Synthetic CSI laboratory and views (waterfall, spectrum, motion score), detector with UNKNOWN/interference, positions for the 3D field (see `docs/landing-demo.md`) | done (teaching model; says nothing about real sensing accuracy) |
| Real CSI source / RF detector replacing the synthetic one, scene manifest | blocked on RF and 3D owners |
| CSI Data Contract (`CSIFrame`, `origin` measured/synthetic), RLCSI v1 wire format, detector ported to `rlgl_core.detection` (parity fixture shared with TypeScript) | done (see `docs/csi.md`) |
| CSI providers: Serial, UDP, Simulated, Recording; detector adapter; `CSI_SOURCE` setting (off by default); CSI recording/replay with measured/synthetic kept apart | done; no real radio tested |
| A configured CSI source is the startup source and selectable in the panel (`/api/source/modes`); falls back to mock with a visible reason if it cannot be opened | done (v0.1.2); no real radio tested |
| ESP-IDF projects `firmware/esp32-csi/sender` and `receiver` (+ shared `rlcsi_wire`, host-tested against Python), CI build for ESP32-S3 (required) and ESP32-C5 (experimental) | written; CI result and hardware behaviour UNVERIFIED |
| Hardware docs: BOM, wiring, single-board assessment, MT7981/mt76 research (`docs/hardware/`) | done; nothing assembled; WAVLINK firmware and own PCB deliberately not started |
| One-command local run: control panel package `rlgl-host` (built web app served by the backend, `start.cmd/ps1/sh`, needs only `uv`), part of every release | done |
| Local-only guardrails: loopback by default, warning for a LAN bind, WebSocket `Origin` check | done; no authentication (by design, documented) |

Implementation decisions: the engine does not associate tracks with players or filter by sequence (coordinator does, via `bind_track`); the mock identity mapping is player *i* ↔ `track-i`, other sources return 409 `IDENTITY_UNVERIFIED` for mode A until an association policy is approved. Live deadlines use a monotonic clock. Selectable are `mock`, `replay` and the CSI source the server was started with (`physical` or `simulation`); any other mode returns 409 `UNSUPPORTED_SOURCE`.

## Next stage

Implement pure Game Engine first using mock normalized observations. Then coordinator, API/WS and B dashboard. Integrate RF detector once it satisfies the agreed port. Extend to A tracking, 3D, virtual controller and Wokwi only with appropriate capability labels. Keep physical integration optional and independent of the delivery schedule. Everything runs locally; only the static landing page (with its in-browser demo) is hosted.
