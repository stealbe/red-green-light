# Firmware (ESP32 traffic-light controller)

Functionally equivalent stand-in for the target controller (Waveshare ESP32-P4 + HUB75 + ES8311):
two LEDs (red/green) and a buzzer on a supported ESP32 DevKit, simulated in Wokwi. It is **not** a
CSI source and says nothing about physical compatibility or sensing accuracy.

| Path | Purpose |
|---|---|
| `esp32/src/protocol.{h,cpp}` | Portable protocol core: JSON-lines parser, command-ID dedupe, monotonic sequence, TTL safe state. No Arduino dependencies. |
| `esp32/src/main.cpp` | Arduino glue: serial lines, LED pins, non-blocking buzzer patterns. |
| `esp32/host/host_main.cpp` | Host harness for the core. |
| `wokwi/` | `diagram.json` (ESP32 + 2 LEDs + buzzer) and `wokwi.toml`. |

**CSI firmware** (the sensing side, ESP-IDF, two independent projects) lives in `esp32-csi/`; see its README and
`docs/hardware/`. The controller below does not use CSI.

## Protocol (docs/hardware.md, docs/schemas)

One JSON object per line, UTF-8, 115200 baud. Host sends `DeviceCommand` (`display.set` / `device.reset`),
the device answers `DeviceAck` (`applied` / `rejected` + `errorCode`). Lines without `status` (e.g.
`{"event":"boot"}`) are device chatter and are ignored by the host.

* Retries reuse the same `commandId`; a duplicate is acknowledged again **without** re-executing (no
  second sound).
* A `sequence` that is not larger than the last applied one is rejected (`STALE_SEQUENCE`).
* No command for 15 s while a light is on -> everything off, no audio (`COMMAND_EXPIRED`). The host
  therefore sends a silent keep-alive every few seconds.
* A red indication during `red_grace` is just a display state: the penalty logic lives in the game
  engine, never in the firmware.

## Verified here (host)

`apps/backend/tests/test_firmware_core.py` compiles `protocol.cpp` with the host C++ compiler
(`g++`/`clang++`, or set `RLGL_CXX`, e.g. `uv run --with ziglang python -m ziglang c++`) and drives it
with commands produced by the Python contract models. It checks acks, duplicates, stale sequences,
invalid input, expiry, millis() wrap-around and link loss.

## UNVERIFIED (needs PlatformIO / Wokwi / hardware)

* `main.cpp` has not been compiled for the ESP32 and `diagram.json` has not been opened in Wokwi.
* Connecting the backend to a simulated board: the backend speaks JSON-lines over TCP
  (`DEVICE_KIND=tcp`, `DEVICE_TCP_HOST`, `DEVICE_TCP_PORT`). The Wokwi CLI serial port is RFC2217; a
  raw TCP connection may see telnet negotiation bytes before the first line (the backend ignores
  unparsable lines, so the first device chatter line may be lost). If Wokwi cannot be bridged this way,
  use a recorded command playback demonstration and state that limitation.
* Pin mapping, current draw and the real HUB75/ES8311 stack must be checked with the RF/3D owners
  before any physical claim.

Build/simulate once PlatformIO and the Wokwi CLI are installed:

```powershell
cd firmware/esp32
pio run
cd ../wokwi
wokwi-cli .          # serial exposed on tcp/4000
```
