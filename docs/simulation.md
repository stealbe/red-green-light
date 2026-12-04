# Simulation and data sources

## Modes

A/B is a feature profile, not a data source. The approved baseline distinguishes simulated, recorded and physical CSI. Add `mock` as an explicit engineering-only source mode so synthetic motion events cannot be mistaken for simulated RF.

| Mode | Input | Pipeline | Evidence |
|---|---|---|---|
| mock | scripted MOVE/STILL/UNKNOWN, optional tracks | normalized observation port | game/integration only |
| simulation | synthetic CSI from RF model, precomputed or live | CSI adapter + detector/tracker | algorithm behavior on model assumptions |
| replay | recorded CSI with provenance | CSI adapter + detector/tracker | behavior on that recording |
| physical | confirmed compatible radio adapter | CSI adapter + detector/tracker | physical performance only after controlled trials |

Replay of normalized observations is allowed for regression testing but must be labelled `mock` or observation replay in diagnostics; it is not CSI replay. Wokwi is a controller simulation, not a CSI source. B supports zone detection; A needs person motion, stable identity association and position capabilities. Unsupported combinations return a clear error. A mock demonstration can show all features but cannot claim successful RF localization.

## Provider lifecycle

Proposed asynchronous ports: `open(config)`, `calibrate()`, `stream(session_context)`, `close()`. CSI providers yield CSI envelopes; observation providers yield normalized observations. Detector consumes CSI and emits observations; tracking pipeline additionally produces track frames. Coordinator selects exactly one active source; never mix sources mid-round. Cancellation and close must be idempotent. Use a session generation token to discard data from closed sources. On missing frames, explicit UNKNOWN or source health event; never substitute STILL.

Source state: unconfigured → loading → calibrating → ready; error may occur at any point. Calibration is performed using an empty or explicitly controlled background scenario according to RF-owner protocol. Record baseline ID, dataset/scene version, algorithm version and calibration outcome. Mock may be ready immediately; real sources cannot claim ready without required calibration. Do not require physical equipment for development.

## Scenario format (proposal)

```json
{
  "schemaVersion": 1,
  "scenarioId": "b-red-violation",
  "gameMode": "B",
  "sceneId": "field-v1",
  "seed": 42,
  "durationMs": 20000,
  "sourceMode": "mock",
  "observationFile": "observations.jsonl",
  "groundTruthFile": "truth.jsonl",
  "provenance": {"kind":"scripted"}
}
```

For RF datasets add CSI manifest/payload reference, source provenance (synthetic or captured), RF parameters, sampling timestamps and simulator/algorithm versions. Use relative paths inside a vetted dataset directory; reject traversal. Large payloads in Git LFS or shared cloud storage; commit small regression fixtures and manifests. Use seeded phase timing and scripted event offsets for deterministic tests. Ensure an event intended to violate RED actually lands in RED for the chosen seed/config.

## Implemented observation replay

`providers/replay.py` plays normalized observations (not CSI) from `simulation/scenarios/<scenarioId>/` (`scenario.json` + `observations.jsonl`). It is an ordinary provider behind `providers/base.py`; the coordinator and game engine contain no replay logic (guarded by `tests/test_replay_scenarios.py`). The manifest adds `trackIds` (declared track-to-participant mapping for mode A), `provenance`, `recommendedConfig` (timing/mode that the recording was scripted for; never a source mode) and `expected` (result a correct run produces, used by tests and QA). Records are `{"tMs", "scope", "trackId", "motion", "quality", "confidence", "position", "zoneId"}` with non-decreasing `tMs`; session/source/sequence are assigned at playback. Playback is 1x on the session clock, EOF ends the stream and the coordinator aborts an active round with `source_unavailable`. Capabilities are derived from the data. Dataset IDs are matched against a strict pattern and resolved only as direct children of the configured scenarios directory (`SCENARIOS_DIR`); invalid datasets return 503 `INVALID_DATASET`, unknown ones 404 `UNKNOWN_DATASET`. A selection that fails leaves the previous source active.

The scenario `a-walk-to-finish` also carries scripted positions (meters, x across / y toward the finish), so the capabilities include `position`; the web field view uses them for display only. Sources without positions show lane layouts and say so; the UI never estimates a position.

## Replay and local demonstration

Replay follows recorded relative times mapped to session time, with 1x as default. If accelerated replay is introduced, advance the virtual game clock and source together; never speed up only CSI while using wall-clock phase deadlines. On EOF report source end; if round still active, abort with source_unavailable. Replaying identical data/settings/seed should reproduce decisions. Keep calibration segment separate from active round time.

The local demonstration uses precomputed scenarios and no GPU requirement. If live Sionna is pursued, isolate compute from API via an adapter and bounded queue; benchmark latency and hardware before deciding on a separate server. Record data loss and compute delays. Provide visible source badge, provenance and capability status on every demonstration screen.
