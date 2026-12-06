# Data contracts

Status: proposed v1 wire format. RF-specific fields require agreement with the Systems & RF Engineer before freezing the CSI schema.

## Conventions

Python uses snake_case internally; JSON uses camelCase via explicit Pydantic aliases. Enumerations are strings. Times are integer milliseconds. Durations are nonnegative; event timestamps are Unix UTC ms, while `sessionTimeMs` is elapsed time in the current session (including countdown). Source recordings can have their own capture clock; the adapter maps it to the session clock. Never compare unrelated clock domains directly. IDs are opaque strings. Confidence, where provided, is in [0,1] and is not a calibrated probability unless validated. Null means unavailable, not zero. Reject non-finite numbers. Wire schema version is `1`; incompatible changes require a new version. Use Pydantic for validation and export JSON Schema for shared contracts; frontend TypeScript types must match these schemas. OpenAPI describes REST; event schemas are exported separately. Keep Python the canonical contract source.

## CSI boundary

The adapter must expose samples together with enough metadata to interpret them. Do not assume all hardware has the same antenna layout, subcarrier indexing, phase calibration or sample frequency. Proposed batch representation: metadata JSON + binary NumPy arrays for offline datasets; raw CSI is not routinely streamed to the browser.

**Implemented (replaces the earlier metadata-plus-opaque-payload proposal):** a single `CSIFrame`
(`core/src/rlgl_core/contracts/csi.py`, schema `docs/schemas/CSIFrame.schema.json`) produced by every
source: `origin` (`measured` / `synthetic`), `sourceId`, `sequence`, `deviceTimestampUs`,
`hostTimestampMs`, `senderMac`, `channel`, `bandwidthMhz`, `rssiDbm`, `noiseFloorDbm`, `layout`,
raw `iq` (int8 imag/real pairs, base64 in JSON) and `firstWordInvalid`. The wire format, providers,
recordings and the detector are described in [csi.md](csi.md).

Still open (RF owner): phase handling and calibration, an antenna axis for multi-chain sources (a
router has two receive chains per band) and layouts other than `lltf-20`; a new radio adds a
`layout`, it does not bend an existing one. Record actual sampling times rather than assuming a
fixed rate; raw CSI is not routinely streamed to the browser.

## Normalized observation (game input)

```json
{
  "schemaVersion": 1,
  "observationId": "obs-001",
  "sessionId": "session-01",
  "sourceId": "mock-01",
  "sequence": 1,
  "sessionTimeMs": 4200,
  "timestampMs": 1795770004200,
  "scope": "zone",
  "trackId": null,
  "motion": "move",
  "confidence": 0.94,
  "quality": "valid",
  "position": null,
  "zoneId": null
}
```

`scope`: zone/person. `motion`: move/still/unknown. `quality`: valid/uncertain/unavailable. Person scope requires `trackId`; zone scope requires null trackId. Position is optional even for a person. Game decisions require valid quality, a current session and a supported scope. Unknown/uncertain observations are not proof of stillness. The RF detector owns confidence interpretation and quality classification; do not introduce an unvalidated global confidence threshold. The coordinator additionally enforces freshness and ordering. A uses person-scoped evidence; B accepts zone or a single configured participant. No assumption that the detector can provide an identity until validated.

## Tracking frame (A)

```json
{
  "schemaVersion": 1,
  "sessionId": "session-01",
  "sourceId": "rf-replay-01",
  "sequence": 18,
  "sessionTimeMs": 5600,
  "tracks": [
    {
      "trackId": "track-01",
      "position": {"x": 2.4, "y": 1.8},
      "zoneId": "playfield",
      "motion": "still",
      "confidence": 0.91,
      "quality": "valid"
    }
  ]
}
```

A frame is a snapshot of currently reported tracks; an absent track is not eliminated. Coordinator maps tracks to session participants only via agreed association rules, never by matching real names. Track loss invalidates the last position for scoring after the freshness budget. For A, per-person motion input should be produced from the same tracking pipeline; avoid counting both zone detection and tracking as separate violations. Track ID continuity, roster association and confidence require RF review.

## Coordinates

Proposal: 2D metric ground plane, origin at left end of starting line as seen facing finish, +x across the field, +y toward finish, +z upward. Three.js maps `(x,y,z)` to `(x,z,-y)`. Dimensions and zone boundaries belong to a versioned scene manifest with meters and coordinate convention, approved by RF and 3D owners. Do not infer units from GLB alone. Position outside the field is diagnostic, not automatically a finish. Track finish requires valid fresh evidence and a configured finish zone. The 3D client interpolates rendering only, never game truth.

## Ground truth (validation only)

```json
{
  "schemaVersion": 1,
  "scenarioId": "scenario-01",
  "sessionTimeMs": 5600,
  "participants": [
    {"truthId": "actor-01", "position": {"x": 2.5, "y": 1.8}, "motion": "still"}
  ]
}
```

Truth IDs and track IDs are different namespaces; evaluator performs matching (or uses an explicit known mapping for mock tests). Store truth, RF input and algorithm output separately. Do not expose truth to the detector. Use the same scene version and aligned timebase for comparisons.

## Events and errors

See websocket.md for the common envelope and api.md for snapshots/error payloads. Publish immutable payloads; never share mutable game objects with adapters. Persist or export a bounded event history for the active demonstration if needed; no mandatory database. Version datasets and retain generation parameters, provenance, sample units and algorithm configuration with each validation run.
