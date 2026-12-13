# REST API

Base prefix `/api` (existing `/api/status` preserved). Proposed contract v1; JSON UTF-8, HTTP status codes, Pydantic validation, OpenAPI via `/docs` and `/openapi.json`. Host commands are authoritative only after backend acceptance. A single active round per backend instance initially.

| Method | Route | Request | Success |
|---|---|---|---|
| GET | /health | — | 200 `{"status":"ok"}` liveness probe (root path, not under `/api`; checks nothing else) |
| GET | /api/status | — | 200 system status and capabilities |
| GET | /api/game | — | 200 GameSnapshot |
| POST | /api/game/start | optional roster | 200 GameSnapshot |
| POST | /api/game/stop | — | 200 GameSnapshot |
| POST | /api/game/reset | — | 200 GameSnapshot |
| POST | /api/game/finish | — | 200 GameSnapshot (B host finish) |
| GET | /api/config | — | 200 GameConfig |
| POST | /api/config | complete GameConfig | 200 GameConfig |
| GET | /api/source | — | 200 SourceStatus |
| POST | /api/source | source selection | 200 SourceStatus |
| POST | /api/source/calibrate | — | 202 SourceStatus |
| GET | /api/source/modes | — | 200 list of source modes this server can open |

The API has no authentication: it is meant for this machine or a trusted LAN. Against DNS rebinding (a foreign site's name resolving to the panel) every HTTP and WebSocket request is checked by its `Host` header: `localhost`, any IP address and the names in `ALLOWED_HOSTS` are answered, anything else gets 400 (a WebSocket is closed with 1008). To open the panel by a machine name from the LAN, add that name to `ALLOWED_HOSTS`.
| GET | /api/players | — | 200 session participant list |
| GET | /api/device | — | 200 DeviceStatus (404 `NO_DEVICE` when no controller is configured) |
| POST | /api/device/virtual/link | `{"up": bool}` | 200 DeviceStatus; engineering aid, virtual controller only, disabled in production |

Configuration and source changes are allowed only in IDLE; if sourceMode changes use `/api/source` (atomic update of effective config), not an inconsistent config update. `/api/config` rejects a differing sourceMode. Calibration runs asynchronously and exposes progress via status/WS; mock may immediately report ready. Starting requires a ready compatible source and valid roster/config. B permits no explicit roster for zone scope or one participant; A requires 2–4 participants and a compatible identity/position capability. If unsupported, return 409; do not silently emulate sensing. Stop/reset close the old source session and invalidate its observations. No public raw-observation ingestion route is planned for v1; use internal ports.

## Sample configuration

```json
{
  "gameMode": "B", "sourceMode": "mock",
  "countdownMs": 3000, "greenMinMs": 3000, "greenMaxMs": 7000,
  "redMinMs": 2000, "redMaxMs": 5000, "redGraceMs": 500,
  "roundTimeoutMs": 60000, "observationMaxAgeMs": 1000,
  "unknownAbortMs": 5000, "seed": null
}
```

`POST /api/source` example: `{"mode":"replay","datasetId":"scenario-01"}`. Mock uses optional scenarioId; synthetic RF may use datasetId or a supported simulation scenario. IDs refer to server-side allowlisted assets, not user-provided filesystem paths. Physical uses configured adapter ID. `/api/source/modes` lists `mock` and `replay` always, plus the CSI source the server was started with (`CSI_SOURCE`, launcher `--serial`/`--udp` → `physical`, `--simulated` → `simulation`); the server starts with that source, and if it cannot be opened it starts with mock and appends ` | <reason>` to the status message (the panel shows it as a warning). `SourceStatus`: mode, sourceId, state (unconfigured/loading/calibrating/ready/error), capabilities (zoneMotion, personMotion, position, rawCsi), message (nullable). Source capability describes actual supported path, not merely the selected UI mode.

`POST /api/game/start` example: `{"players":[{"id":"player-01"}]}`. Player IDs unique in session. For A association of tracks with participant IDs must be configured and validated, or use an explicitly approved dynamic roster policy. A cannot be started on unverified identity mapping by default.

## GameSnapshot

```json
{
  "schemaVersion": 1,
  "sessionId": "session-01",
  "revision": 3,
  "phase": "green",
  "gameMode": "B",
  "sourceMode": "mock",
  "sessionTimeMs": 3100,
  "phaseEndsAtSessionMs": 7500,
  "roundEndsAtSessionMs": 63000,
  "players": [{"id":"player-01","status":"active","motion":"unknown","trackId":null}],
  "zoneMotion": "unknown",
  "result": null,
  "lastEventSequence": 8
}
```

IDLE has null sessionId/deadlines, empty roster and null result. A final result contains reason (`winner`, `violation`, `all_eliminated`, `timeout`, `stopped`, `source_unavailable`), winnerId nullable and finishedAtSessionMs. B anonymous zone finish may have null winnerId even when finish succeeds; use reason `winner` to indicate successful round. Revision increases on authoritative changes; time fields can advance without a revision change. Snapshot includes the latest emitted sequence atomically for WS resynchronization. `/api/status` retains existing name/status/version/environment and adds source state and capabilities.

## Errors

```json
{"error":{"code":"INVALID_PHASE","message":"Reset the round before starting.","details":null}}
```

| HTTP | Meaning |
|---|---|
| 400 | Semantic input error |
| 401 / 403 | Reserved (no authentication: the API is local-only) |
| 404 | Unknown dataset or resource ID |
| 409 | Wrong phase, unsupported capability, source not ready |
| 422 | Schema/validation error |
| 503 | Required subsystem unavailable |

Normalize FastAPI validation errors into the envelope while preserving useful field paths; no stack traces in production. Serialize commands in coordinator; repeated start returns 409, repeated stop/reset are safe. The API is local-only by project decision: the backend listens on loopback and is never published, so there is no application authentication. 401/403 are reserved and not used in v1. Do not bind the backend to a non-loopback address.
