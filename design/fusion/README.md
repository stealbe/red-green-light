# RLGL - Fusion models

Status: the enclosure is modelled (see `rlgl-final.f3d`); nothing has been printed yet. The older
components-only files below are kept as the source of the electronic parts.

## Files

| Path | What |
|---|---|
| `rlgl-final.f3d` | **current model**: printed shell (BODY, FRONT_PANEL, REAR_COVER, PARTITION, CELL_BAR, HANDLE), lights, boards, cells, wiring, fasteners, feet. Exported archive of the working Fusion document (the document itself may be newer). Whole assembly as STEP: `../print/receiver/RLGL_assembly.step`. |
| `rlgl-node-tx.f3d` | **transmitter**: the Node TX (base, sleeve, lid, role ring, a real 3 mm power LED with a resistor; no stand) with the ESP32-S3 board (YD clone with the WROOM-1U module), antenna, pigtail, threaded fasteners, an 18650 with an IP5306 USB-C charger module (20 x 25 mm) and a rear USB-C charging socket. A separate document; STEP: `../print/transmitter/RLGL_node_tx_assembly.step`. |
| `rlgl-components.f3d` | older components-only assembly: 01 CSI TX, 02 CSI RX (ESP32-S3 class), 03 CTRL (ESP32-DevKitC V4 class, 35 parts), red + green 5 mm LED, 2 x 330R resistor, buzzer. Direct-modelling design (no timeline), `PARTS LIBRARY - CTRL` is a hidden helper component. |
| `library/esp32-s3-devkitc-1_YD-clone.f3d` | ESP32-S3 DevKitC-1 class board alone, 110 components / 252 bodies |
| `library/esp32-devkitc-v4-ctrl_assembled.f3d` | CTRL board alone (opens flat; the assembly above is the reference) |
| `rlgl-components-wip.f3d` | earlier work-in-progress assembly (superseded, can be deleted) |
| `../blender/fusion/build_fusion*.py` | the scripts that build the model inside Fusion (stages 1-16, run through the Fusion MCP); `build_node1.py`, `build_node2.py` and `build_node3.py` build the transmitter. See `../README.md` |
| `sources/` | original downloaded model files, one folder per origin (untrusted data, never executed) |

## Model sources and licences

| Part | Source | Licence | Notes |
|---|---|---|---|
| ESP32-S3 board (TX, RX) | `shkuznetsov/YD-ESP32-S3` (`YD-ESP32-S3.step`), 3D model by David Scambell (GrabCAD) | repo: MIT; model author's own licence NOT stated | **A clone** of DevKitC-1 (VCC-GND YD-ESP32-S3): USB-C x2, not Espressif's original. Dimensions to be checked against the real board. |
| ESP32-WROOM-32E module | `espressif/kicad-libraries` (`ESP32-WROOM-32E.STEP`) | CC-BY-SA 4.0 | official, detailed (718 components incl. antenna and castellations) |
| Pin header, micro-USB, QFN-28, SOT-223, SOT-23, 0402 R/C, 0603 LED, SOD diodes, tact switch, 5 mm LED, 0207 resistor, buzzer | `KiCad/kicad-packages3D` | CC-BY-SA 4.0 with KiCad's design exception | generic package models, not the exact parts of the DevKit |
| CTRL board outline and header pattern | Espressif `ESP32-DevKitC.kicad_mod` footprint (CC-BY-SA 4.0) | | 27.9 mm wide, 2 x 19 pins, 25.4 mm row spacing |
| Keystone 1042 holder, 12x9.5 buzzer, PCM12 switch, 5 mm and 0603 LEDs, 0207 resistor, 1x03 pin header and pin socket, SOIC-8, 0402 capacitor | `KiCad/kicad-packages3D` (downloaded STEP files in `sources/kicad-packages3d`) | CC-BY-SA 4.0 with KiCad's design exception | placed as native bodies in the final model |
| CTRL component placement | `chackojose2005-zodiac/ESP32-DevKit-Custom` (MIT), an open KiCad clone of DevKitC V4 | MIT | **approximate**: positions re-mapped to Espressif's outline; this is not Espressif's real layout |

## Known limits (do not claim otherwise)

* No copper tracks: none of the open models contain them (real boards hide tracks under solder mask).
  Pads on the CTRL board are modelled; vias and inner layers are not.
* CTRL component positions are approximate; part types are generic packages.
* The YD board is a third-party clone. USB-C is accepted for the model.
* The buzzer model is a generic 12 x 9.5 mm KiCad part; the BOM's "active buzzer module" is not modelled.
* Nothing here has been checked against a physical board.
* The enclosure has not been printed. Fits (T-rails 0.1-0.2 mm per side), the partition fork and the optics (lens and reflector, designed by hand, not a library part) are checked only in CAD.
