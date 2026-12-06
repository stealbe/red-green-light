# One ESP32-S3 as CSI receiver and game controller?

**Verdict: feasible in principle, recommended as a later optimisation, not as the first design.
UNVERIFIED on hardware** — nothing below has been run.

## Why it should work

* The two jobs barely overlap in resources. The receiver listens on one fixed channel and never
  joins a network (no AP, no ESP-NOW transmissions of its own), so the radio is not shared with
  anything. The controller needs two LEDs, a buzzer and a slow command link.
* The CSI callback runs in the Wi-Fi task and only queues bytes; LED/buzzer control and command
  parsing are separate tasks. At 100 frames/s the data rate is about 16 kB/s.
* Fewer boards: one purchase, one flash, one cable, lower BOM.

## Where it can hurt

| Risk | Why it matters | Mitigation |
|---|---|---|
| **One serial link, two protocols** | CSI is binary frames out; the controller is JSON lines in and out. On one UART they interleave. | Use two links: CSI on the UART port (CP2102, UART0), game commands on the native USB port (USB-Serial/JTAG). One board, two cables, two COM ports. Or one cable with a decoder that separates binary from text (possible: the RLCSI decoder already skips text, but it couples the two and makes the controller harder to test). Prefer two links. |
| Fault coupling | A controller bug (blocked task, watchdog) must not stop CSI, and the reverse. | Separate tasks and queues, task watchdogs, the existing TTL safe state on the controller side. |
| RF interference from the buzzer and LED wiring | Long wires next to the antenna can disturb the measurement. | Keep the antenna end of the module clear; keep the buzzer wiring short and away; check measured RSSI/noise floor with and without the buzzer. |
| Timing of the safety rule | The red light must be driven only on a valid command and fall back to safe state on link loss. | Reuse `firmware/esp32/src/protocol.*` unchanged as a component. |
| Pin budget | The DevKit has enough GPIO, but strapping and USB pins must be avoided. | GPIO4, 5, 6 (see [wiring.md](wiring.md)). |
| The final display | The concept's traffic light is a HUB75 panel on a different board (Waveshare ESP32-P4). | The single-board option applies to the LED/buzzer prototype only. |

## What this means for the firmware, CAD and PCB

* **Firmware:** keep `rlcsi_wire` and the CSI receiver as a component with its own tasks, so a
  `controller` component can be added to the same image later. Do not let the CSI code write to
  stdout or share the UART with anything else.
* **CAD:** leave room for two USB-C ports and keep the antenna end of the S3 module outside any
  metal or dense enclosure walls.
* **PCB:** if a distribution board is made, it carries only the LED/buzzer connectors and power; it
  must not run signal wires past the antenna.

## Decision gates (before merging the two roles)

1. The receiver measures reliably for an hour alone (frame loss, RSSI stability).
2. The same, with the controller running and the buzzer sounding.
3. The difference in noise floor and in detector score for an empty room is within the run-to-run
   spread of the receiver alone.

Until these are measured, the receiver and the controller stay separate firmwares.
