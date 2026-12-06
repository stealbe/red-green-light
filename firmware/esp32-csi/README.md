# CSI firmware (ESP-IDF): sender and receiver

Two independent ESP-IDF projects. They share only `components/rlcsi_wire` (the frame format and
the sender MAC) and nothing else; either can be rebuilt, flashed and replaced alone.

| Project | Does | Output |
|---|---|---|
| `sender/` | broadcasts a small ESP-NOW packet ~100 times a second at 6 Mbit/s, 20 MHz | radio only |
| `receiver/` | takes CSI from each packet and streams RLCSI v1 binary frames | USB-UART, 921600 baud |

Targets: **ESP32-S3 (primary, required to build)**; ESP32-C5 (2.4 GHz mode, experimental, allowed to
fail in CI). ESP32-C6 is not supported. The code uses no chip-specific pin or peripheral, so another
classic target (ESP32, S2, C3) should work with the same sources (UNVERIFIED).

## Build

ESP-IDF v5.5 (the version CI uses). With IDF installed:

```
cd firmware/esp32-csi/receiver      # or sender
idf.py set-target esp32s3
idf.py menuconfig                   # RLGL CSI receiver/sender: channel (same on both!)
idf.py build flash monitor
```

No ESP-IDF is needed to test the frame format: `core/tests/test_csi_firmware_wire.py` compiles
`components/rlcsi_wire` with any C compiler and compares its bytes with the Python encoder.

## Verified here / not verified

* VERIFIED: the C frame encoder is byte-identical to the Python one, including the CRC, unknown
  RSSI/noise floor and bounds checks (host test, compiled with `-Wall -Wextra -Werror`).
* CI builds both projects for ESP32-S3 (and, as an experiment, ESP32-C5). That job had **not run**
  when this was written; ESP-IDF API usage follows the official `esp-csi` examples (`csi_send`,
  `csi_recv`) but is not compile-checked locally.
* UNVERIFIED: any behaviour on a real board: that ESP-NOW at 6 Mbit/s non-HT yields exactly one
  128-byte LLTF block, the CSI callback rate, the amplitude/phase quality, and the frame loss at
  921600 baud. The receiver ignores every packet whose CSI length is not 128 bytes and counts them.

## Design notes

* The Wi-Fi callback runs in the Wi-Fi task: it filters by sender MAC, encodes into a fixed buffer
  and pushes to a queue; one task owns the UART. A full queue drops the frame and counts it.
* The receiver stays in promiscuous mode on one fixed channel and never joins a network.
* Receiver CSI is limited to the legacy LLTF so it maps onto the contract's `lltf-20` layout.
* UDP is a host-side transport (`UdpCsiProvider`) for sources that send datagrams; this firmware
  uses the serial link only.
* Not done: OTA, a UDP transmitter, merging with the game controller
  ([docs/hardware/single-board.md](../../docs/hardware/single-board.md)).
