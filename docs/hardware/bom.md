# Bill of materials: CSI kit (v0)

Prices and stock change; none are recorded here. "Verified" means the part number appeared in a
distributor listing when this file was written (2026-12); links to distributors are search or
product pages and may move. Anything marked UNVERIFIED must be checked before ordering.

## Core (needed for the first working CSI link)

| # | Item | Qty | Exact model | Key specs | Where to buy | Verified analogues |
|---|---|---|---|---|---|---|
| 1 | Development board, **receiver** | 1 | **Espressif ESP32-S3-DevKitC-1-N8** | ESP32-S3-WROOM-1-N8 module; 2.4 GHz Wi-Fi 4 + BLE 5; 8 MB flash; two USB-C ports (UART bridge + native USB); pin headers | [Mouser](https://mouser.com/ProductDetail/Espressif-Systems/ESP32-S3-DevKitC-1-N8?qs=Wj/Vkw3K+MCTHFMHLvA1pQ%3D%3D), [DigiKey](https://digikey.com/en/products/detail/espressif-systems/ESP32-S3-DEVKITC-1-N8/15199021) (DigiKey PN `1965-ESP32-S3-DEVKITC-1-N8-ND`), Espressif's own storefronts (UNVERIFIED) | `ESP32-S3-DevKitC-1U-N8` (external-antenna connector; same chip) — listed at [DigiKey](https://digikey.com/en/products/detail/espressif-systems/ESP32-S3-DEVKITC-1U-N8/16162645) and [Mouser](https://www.mouser.com/ProductDetail/Espressif-Systems/ESP32-S3-DevKitC-1U-N8?qs=Li%252BoUPsLEnt6p%252BOu3d2jKw%3D%3D). Other `-N8R2`/`-N16R8` variants exist (UNVERIFIED availability); `-N8R8` is scheduled for obsolescence at Mouser — avoid. |
| 2 | Development board, **sender** | 1 | same as #1 | the sender only transmits; any board of the same family works | same | same |
| 3 | USB cable, USB-A to USB-C, data (not charge-only) | 2 | any | must carry data for flashing and the CSI stream | any electronics shop | — |
| 4 | USB power for the sender | 1 | any 5 V USB charger or power bank (≥ 500 mA) | the sender needs no PC after flashing | any | — |
| 5 | A PC with a free USB port | 1 | Windows / Linux / macOS | runs the RLGL backend | — | — |

The sender and the receiver are the same board on purpose: one thing to buy, one thing to keep as a
spare. Keep them 3–6 m apart in the room (UNVERIFIED: the best placement is an open question until
a first measurement).

## Game indicators (prototype, optional; see [wiring.md](wiring.md))

These are generic parts; choose by specification, from any supplier.

| # | Item | Qty | Specification | Notes |
|---|---|---|---|---|
| 6 | LED, red, 5 mm, through-hole | 1 | forward voltage ≈ 2 V, ≤ 20 mA | the RED indicator |
| 7 | LED, green, 5 mm, through-hole | 1 | forward voltage ≈ 2–3 V, ≤ 20 mA | the GREEN indicator |
| 8 | Resistor 330 Ω, 1/4 W | 2 | ±5 % or better | one per LED; 220 Ω is brighter and still safe |
| 9 | Active buzzer module | 1 | 3.3 V compatible, active (has its own oscillator) | a *passive* buzzer needs a tone signal and is **not** what the firmware drives |
| 10 | Solderless breadboard, 400 points | 1 | any | no soldering |
| 11 | Jumper wires, male-to-male | ≥ 6 | any | |

For the final traffic-light display the project concept uses a Waveshare ESP32-P4 board with a HUB75
panel; that part is outside this v0 kit and not specified here.

## Experimental (optional)

| Item | Model | Why |
|---|---|---|
| 5 GHz CSI experiments | Espressif **ESP32-C5-DevKitC-1** (UNVERIFIED availability and price) | the only ESP32 with dual-band Wi-Fi 6 here; the firmware builds for it in CI as an experiment and has never run on one |
| Router CSI | WAVLINK WL-WN586X3 Rev A (third-party project ran it, see [wavlink-mt7981.md](wavlink-mt7981.md)) | **not required** for the product; do not buy for RLGL unless that research becomes a goal |

## Not in the BOM on purpose

* No custom PCB. If a distribution board is ever drawn, it is power + connectors only.
* No soldered microcontroller or RF module; only ready boards.
* Enclosure: CAD and printable files are in [design/](../../design/README.md) (two devices, each with its own guide listing the printed parts, screws and purchased parts: [receiver tower](../../design/print/receiver/PRINT_GUIDE.md) and [transmitter node](../../design/print/transmitter/PRINT_GUIDE.md)). The receiver enclosure was designed around a different electronics set than the lines above (YD-ESP32-S3 board, IP5306 USB-C charger module, 3 x 18650 in Keystone 1042 holders, 12x9.5 buzzer, PCM12 slide switch); the transmitter node holds one YD-ESP32-S3 board with an external antenna (57.15 x 27.94 mm; the BOM line above names the original DevKitC-1, 62.74 x 25.4 mm, which is a different board), one 18650 with protection and an IP5306 USB-C charger module (20 x 25 mm) charged through a rear USB-C socket. Reconcile the two lists before the first build.
