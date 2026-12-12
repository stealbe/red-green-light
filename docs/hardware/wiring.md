# Wiring

No soldering and no electronics knowledge needed: everything plugs into a breadboard or a USB port.

## 1. The CSI link (two boards)

```
  ┌────────────────────┐  radio, 2.4 GHz   ┌────────────────────┐
  │ SENDER             │  ~100 packets/s   │ RECEIVER           │
  │ ESP32-S3-DevKitC-1 │ ───────────────▶  │ ESP32-S3-DevKitC-1 │
  └─────────┬──────────┘                   └─────────┬──────────┘
        USB (power only)                    USB-C port "UART" ──▶ PC (CSI stream + flashing)
```

| Step | Do |
|---|---|
| 1 | Flash the sender and the receiver ([firmware/esp32-csi](../../firmware/esp32-csi/README.md)). |
| 2 | Power the sender from any USB charger, 3–6 m from the receiver. |
| 3 | Plug the receiver's port labelled **UART** into the PC. This is the CP2102 bridge on UART0; the stream runs at 921600 baud. |
| 4 | On the PC find the serial port (Windows `COMx` in Device Manager; Linux `/dev/ttyUSB0`). |
| 5 | Start the control panel with `start.cmd --serial <port>` (`./start.sh` on Linux, macOS; from the sources: the backend with `CSI_SOURCE=serial CSI_SERIAL_PORT=<port>`). A yellow warning in the panel means the port could not be opened. |

The second USB-C port ("USB", native) is not used by this firmware; do not connect both ports to
the same PC for CSI.

## 2. Game indicators (optional prototype)

On the receiver board, or on a third board (see [single-board.md](single-board.md)). Pins are chosen
to avoid the ESP32-S3 strapping pins (GPIO0, 3, 45, 46) and the USB pins (19, 20). The indicator
firmware is the existing `firmware/esp32` protocol port; its pin numbers target a classic ESP32 and
are not yet re-mapped to these S3 pins (UNVERIFIED, to be done with the first S3 build).

| Part | Board pin | Then to |
|---|---|---|
| RED LED anode (long leg) | GPIO4 | through a 330 Ω resistor from GPIO4 to the anode |
| RED LED cathode (short leg) | GND | |
| GREEN LED anode | GPIO5 | through a 330 Ω resistor |
| GREEN LED cathode | GND | |
| Buzzer module `+` | GPIO6 | active buzzer, 3.3 V logic |
| Buzzer module `-` | GND | |

Check before powering: LED long leg towards the resistor, short leg to GND; nothing connected to
5 V or to a pin not listed above.

## 3. What can go wrong

| Symptom | Likely cause |
|---|---|
| No serial port appears | charge-only cable, or the native USB port was used |
| Port opens, no frames | sender and receiver on different channels (the same `RLCSI_CHANNEL` in `menuconfig`) |
| Many `bad` / `lost` frames | wrong baud, or a busy channel: change the channel |
