# WebSocket protocol

Endpoint `/ws/events`. Server-to-client stream for realtime state and diagnostics; use REST for host commands. Browser constructs URL from configured relative path and current origin (ws for HTTP, wss for HTTPS); in local development the Vite proxy forwards `/ws` to the backend. Browsers do not apply CORS to WebSockets, so the server checks the `Origin` header itself and closes the connection with code 1008 for a page from another site; allowed are no Origin (non-browser clients), a loopback page (`localhost`, `127.0.0.1`, `[::1]`, any port), the host the panel was opened at, and `CORS_ORIGINS`.

## Envelope

```json
{
  "schemaVersion": 1,
  "type": "game.violation",
  "sequence": 9,
  "sessionId": "session-01",
  "timestampMs": 1795770008400,
  "sessionTimeMs": 8400,
  "data": {"playerId":"player-01","phase":"red","observationId":"obs-09"}
}
```

`sequence` increases per backend process stream, across sessions, and is never reset on game reset. On process restart the sequence may restart; each connection begins with a fresh snapshot. `sessionId` and sessionTimeMs may be null outside a round. `game.state` and initial `system.snapshot` carry the full GameSnapshot from api.md. For `system.snapshot`, envelope sequence equals snapshot.lastEventSequence, not a new global event. The publisher keeps one ordered sequence for authoritative messages; diagnostics may be sampled before publication, not after assigning sequences.

| Type | Data |
|---|---|
| system.snapshot | initial GameSnapshot plus SourceStatus (data.game, data.source) |
| game.state | GameSnapshot |
| game.started | session ID and frozen configuration |
| game.finished | RoundResult |
| game.violation | playerId nullable for B zone, phase, observationId |
| player.updated | PlayerState projection |
| detection.result | normalized observation |
| tracking.frame | TrackingFrame |
| source.updated | SourceStatus |
| device.updated | controller health and display state |
| system.error | error code, message, recoverable flag |
| system.heartbeat | server time, latest sequence, health (connection-local, not sequenced as a domain event) |

Heartbeat messages use the current last published sequence and do not advance it. Send roughly every 15 seconds; clients can consider the connection stale after ~45 seconds (proposed). No client commands through WS v1. Browser should close invalid or unsupported schema connections and show error state.

## Ordering and reconnect

On subscription, atomically capture snapshot and register a bounded subscriber queue before allowing later events to flow. Send snapshot first, then events strictly after its sequence. Client replaces store on snapshot, ignores duplicates, applies later messages in order. A sequence gap triggers a new connection and snapshot, not guessed state. On disconnect retry with exponential backoff and jitter (e.g. 0.5–10 s), show disconnected/stale status, disable host controls until authoritative state is refreshed. REST replies may update the store only if they are at least as recent as its revision and stream position; ignore old responses. Reconnect does not replay transient notifications unless explicitly implemented.

## Backpressure and telemetry

Never block game progress on a slow browser. Bound per-client queue (initial proposal 256 messages), disconnect slow subscribers and let them resync. Do not drop authoritative events without signalling a gap. Downsample tracking and diagnostics before publishing (initial 10 Hz tracking, 5 Hz diagnostics, configurable). Raw high-rate CSI stays in backend/datasets; send aggregated graph data via a future diagnostics API/stream. Heartbeats are connection-local. Keep game state as authoritative, render smooth motion through interpolation, mark stale positions visibly. No polling loop needed for normal state updates.

The stream is local-only (no authentication). Do not expose secrets in event payloads or URL query strings.
