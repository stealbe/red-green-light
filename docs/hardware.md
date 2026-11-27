# Hardware integration

The team baseline specifies ESP32 indication/audio only in A, with Waveshare ESP32-P4-WIFI6-DB (P4 + C5), HUB75 64×32, ES8311 and speaker as candidates. B does not require the controller. Netis N3 CSI/OpenWrt support, C5 CSI transport, pin mapping and power budgets are not confirmed. Wokwi may use functionally equivalent supported hardware. Do not claim physical compatibility until tested.

## Ports and responsibilities

Game engine emits events; coordinator translates a complete game snapshot into a desired device state. Controller is a consumer, never a second authoritative game engine. Proposed Python protocol:

```python
from typing import Protocol

class HardwareController(Protocol):
    async def connect(self) -> None: ...
    async def apply(self, command: "DeviceCommand") -> "DeviceAck": ...
    async def disconnect(self) -> None: ...
```

Types in the shared contracts package. Implement VirtualController first (state displayed in web), then WokwiController and optional PhysicalController. B uses no-op controller or no controller. CSI acquisition is a separate port even when C5 is physically on the same board. No blocking hardware calls in the game engine.

## Proposed command protocol

```json
{
  "schemaVersion": 1,
  "commandId": "cmd-0007",
  "sessionId": "session-01",
  "sequence": 7,
  "type": "display.set",
  "data": {"light":"red","phase":"red_grace","remainingMs":500,"soundCue":"red"}
}
```

Other commands: `display.set` with light off/green/red, phase and remaining time; `device.reset` to clear display and sound. For violation/finish cues include optional `soundCue` (violation/finish/none), display message and winner ID only if available. Red grace uses red indication but no penalty until actual RED. Use command IDs and monotonically increasing controller sequence; deduplicate repeated commands and do not replay sounds on retry. On reconnect send latest desired display state without replaying stale sounds. Controller acknowledges commandId, sequence, status (applied/rejected/error), optional errorCode. Bound retries and timeout; report controller health over `device.updated`. Controller error does not alter scoring. On disconnect or command expiry, disable audio and use agreed safe indication (proposed off); show disconnected to host. No stale green signal should persist indefinitely.

## Transport

Start with in-memory virtual controller. For Wokwi/physical integration choose a transport supported by tested target (serial JSON lines or authenticated local network bridge are candidates, not selected). Keep transport independent of command schema. Firmware uses C/C++, ESP-IDF, FreeRTOS, peripheral drivers and a command dispatcher. Wokwi simulation can inject MOVE/STILL/UNKNOWN for controller demonstration, but must label these as virtual and not claim raw CSI. If Wokwi cannot connect to live backend in chosen configuration, use an explicit recorded command playback demonstration and state the limitation.

## Verification gates

- Virtual: green/red/grace, timer, violation, finish, reset, disconnect.
- Wokwi: verify supported MCU/peripheral substitutes, command parser and indication/audio equivalents.
- Physical optional: verify PCB/GPIO/logic levels/current, HUB75 driver support, audio codec, power supply and CSI capabilities with RF/3D owners before deployment.
- Reuse the same logical command/ack schema across implementations. Device does not require player smartphones or wearable sensors.
