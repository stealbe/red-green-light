# RLGL hardware: build it from off-the-shelf parts

Principle: **the device is assembled from mass-market modules** with official documentation, an
SDK and more than one supplier. Custom boards, if they ever exist, are only adapters and
distribution boards (power, connectors, peripherals) — never complex electronics designed from
scratch. A person should be able to:

1. open the BOM ([bom.md](bom.md));
2. buy the parts from several shops;
3. print the enclosure (CAD and print files: [design/](../../design/README.md), guides: [receiver tower](../../design/print/receiver/PRINT_GUIDE.md) and [transmitter node](../../design/print/transmitter/PRINT_GUIDE.md); both modelled and checked in CAD, **not printed or assembled yet**);
4. connect the modules by the diagram ([wiring.md](wiring.md));
5. flash the firmware ([firmware/esp32-csi](../../firmware/esp32-csi/README.md));
6. get a working device.

## Rules for choosing hardware

1. No rare parts and nothing a single supplier carries.
2. No hard dependency on a particular router revision or a modified driver.
3. The CSI platform is verified first on the **ESP32-S3-DevKitC-1**.
4. **ESP32-C5** is an alternative for 5 GHz experiments only.
5. **WAVLINK** is an optional experimental platform until a practical need is shown
   ([wavlink-mt7981.md](wavlink-mt7981.md)).
6. Ready-made development boards, not hand-soldered microcontrollers.
7. Own PCBs only for power, connector and peripheral distribution.
8. Every component has a BOM line: exact model, key specs, several suppliers, verified analogues.
9. Every connection is documented so that no electronics skills are needed.

## Documents

| File | What it is |
|---|---|
| [bom.md](bom.md) | bill of materials with suppliers and analogues |
| [wiring.md](wiring.md) | step-by-step connections |
| [single-board.md](single-board.md) | can one ESP32-S3 be both CSI receiver and game controller? |
| [wavlink-mt7981.md](wavlink-mt7981.md) | research: CSI on MediaTek MT7981 / modified mt76 |

## Status

Nothing here has been assembled or measured. The enclosure is a finished CAD model with printable STL files, but no part has been printed yet. Firmware is built in CI only. Specifications that
depend on a physical test (range, room size, antenna placement) are open until the first build.
