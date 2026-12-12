# CSI: contract, sources, recordings, detector

One structure for every CSI source. The ESP32 receiver, the simulator, a recording and (later) an
experimental router all produce the same `CSIFrame`; the detector and the game cannot tell them
apart, except through `origin`.

```
 ESP32 receiver ──serial──┐
 ESP32 / other  ──UDP─────┤
 simulator ───────────────┼─▶ CSIProvider ─▶ CSIFrame ─▶ MotionPipeline ─▶ MotionObservation ─▶ game
 recording ───────────────┘   (providers/csi)  (contract)  (rlgl_core.detection)  (existing)
```

## CSIFrame (`rlgl_core.contracts.csi`, schema: `docs/schemas/CSIFrame.schema.json`)

| Field | Meaning |
|---|---|
| `origin` | `measured` (a radio produced it) or `synthetic` (software made it). Mandatory everywhere. |
| `sourceId`, `sequence` | provider id; per-device counter (uint32, wraps) |
| `deviceTimestampUs` | the receiver's own microsecond clock (ESP32 `rx_ctrl.timestamp`); wraps; nullable |
| `hostTimestampMs` | when the host received it (unix ms); assigned by the provider, not by the device |
| `senderMac` | transmitter of the measured packet (`aa:bb:cc:dd:ee:ff`) |
| `channel`, `bandwidthMhz` | radio parameters (`20`, `40`, `80`) |
| `rssiDbm`, `noiseFloorDbm` | nullable when the radio does not report them |
| `layout` | how `iq` is organised; only `lltf-20` exists: 64 subcarriers in the order 0..+31, -32..-1 |
| `iq` | raw data, base64 in JSON: signed 8-bit pairs `[imag, real, ...]`, exactly as ESP32 reports |
| `firstWordInvalid` | ESP32 flag: the first 4 bytes of `iq` are invalid (hardware limitation) |

Nothing is normalised away: sequence, both timestamps, RSSI, noise floor, channel, bandwidth, sender
MAC and the raw I/Q all survive from the radio to a recording. A simulator quantises to the same
int8 pairs, so a synthetic frame has the same shape as a measured one. A new radio that cannot fit
the contract adds a `layout`; it never bends an existing one.

## Wire format RLCSI v1 (receiver → host)

Defined in `core/src/rlgl_core/csi/wire.py` (Python) and
`firmware/esp32-csi/components/rlcsi_wire` (C). 32-byte header, `iq`, CRC-32. A serial stream is
resynchronised on the magic `RLCS`, so boot messages and corrupt bytes are skipped and counted; one
UDP datagram carries one frame. `core/tests/test_csi_firmware_wire.py` compiles the firmware encoder
and compares its bytes with the Python encoder.

## Providers (`apps/backend/providers/csi`)

All implement the core `CSIProvider` contract (`open / calibrate / stream / close`).

| Provider | Source | origin | Notes |
|---|---|---|---|
| `SerialCsiProvider` | receiver USB-UART (pyserial) | measured | 921600 baud; reader thread; clear errors if the port is missing |
| `UdpCsiProvider` | UDP datagrams | measured | binds `127.0.0.1` by default; use `0.0.0.0` only deliberately |
| `SimulatedCsiProvider` | `SyntheticCsiGenerator` | **synthetic** | `describe()` says SYNTHETIC |
| `RecordingCsiProvider` | a recording file | from the file header | lossless, paced by device timestamps |

Each counts `received / lost (sequence gaps) / duplicates / resets / dropped / bad`. The queue is
bounded; a slow consumer loses the oldest frames and the loss is counted.

`CsiObservationProvider` is the only place where frames meet detection: it calibrates on an empty
room (150 frames), then yields one zone `MotionObservation` every 10 frames. It refuses a source
that changes `origin` mid-stream. The frame source under it is injected, so serial, UDP, simulator
and recording are interchangeable (`test_sources_are_interchangeable_same_frames_same_decisions`).

### Enabling a source

Off by default (`CSI_SOURCE=none`): nothing changes for an existing install.

| `CSI_SOURCE` | Registered as source mode | Other settings |
|---|---|---|
| `serial` | `physical` | `CSI_SERIAL_PORT` (`COM7`, `/dev/ttyUSB0`), `CSI_SERIAL_BAUD` |
| `udp` | `physical` | `CSI_UDP_HOST`, `CSI_UDP_PORT` |
| `simulated` | `simulation` | none |

The launcher flags `--serial`, `--udp`, `--simulated` set these. A configured source is the one the
server **starts with**, and `/api/source/modes` offers it to the panel next to `mock` and `replay`. If
it cannot be opened at startup, the server starts on `mock` and appends ` | <reason>` to the source
status message (the panel shows it as a warning); it can be retried from the panel.

Recording playback is available as `RecordingCsiProvider` (code and tests); it is not wired to a
source mode yet, because `replay` already means "scripted observation scenarios".

## Recordings (`rlgl_core.csi.recording`)

JSON lines: a header (`format`, `version`, `origin`, `createdAt`, `description`, `device`), then one
frame per line. `RecordingStore(root)` keeps `measured/` and `synthetic/` apart:

* the header names the origin and every frame must match it;
* a writer refuses a frame of the other origin, and a path inside the other origin's directory;
* a file moved into the wrong directory is refused on reading;
* names are plain `*.jsonl`, an existing file is never overwritten.

## Detector (`rlgl_core.detection`)

A port of `apps/web/src/csi/detector.ts`: mean per-subcarrier amplitude variance over a 40-frame
window relative to the empty-room variance; `still ≤ 5`, `move ≥ 20`, otherwise `unknown` (not
guessed). Parity is tested from both sides against `simulation/csi/detector-parity.json`
(`detector.parity.test.ts` and `test_detection.py`); regenerate it only on purpose:
`RLGL_WRITE_PARITY=1 npx vitest run src/csi/detector.parity.test.ts`. The Python side is float64 and
the TypeScript side float32, hence a small relative tolerance.

## What is not claimed

* The thresholds were tuned on the synthetic model. Nothing here says how well real Wi-Fi CSI
  separates a moving person from a still one; that needs recordings from the physical room.
* The firmware builds in CI but has not been run on a board (UNVERIFIED on hardware).
* The `lltf-20` layout and the `first_word_invalid` handling follow the ESP-IDF documentation; they
  are checked against synthetic data only.
