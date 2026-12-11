# RLGL enclosure: CAD and print files

Status: the enclosure is **modelled and checked in CAD only**. Nothing has been printed, assembled or
tested on a physical device. Optics (lens and reflector) are hand-designed and not verified for light output.

## What is where

| Path | What |
|---|---|
| `fusion/` | Fusion 360 model (source of truth) and the component sources. Start with `fusion/README.md`. |
| `fusion/rlgl-final.f3d` | **receiver**: the current model (exported archive of the working document) |
| `fusion/rlgl-node-tx.f3d` | **transmitter**: the Node TX model, a separate Fusion document (Z up, same units) |
| `blender/` | Blender scripts: the originally approved shell, renders, and the exporter of library-part meshes. The shell is superseded by Fusion. |
| `blender/fusion/build_fusion*.py` | the scripts that build the receiver model in Fusion (run inside Fusion): shell, panels, rails, screws, handle, boards, cells, wiring, feet, partition fork |
| `blender/fusion/build_node1.py`, `build_node2.py`, `build_node3.py` | the scripts that build the transmitter node (printed parts and board; grouping, threaded fasteners, battery and charger module, rear USB-C socket, vents) |
| `landing_peview/` | the project's hardware concept page (`RLGL - ... .zip`): station Signal and node Node drawings that the transmitter follows |
| `print/receiver/` | **receiver (the traffic-light tower, CSI RX)**: `*.stl` (mm), `RLGL_assembly.step`, `PRINT_GUIDE.md` (part list, orientation, slicer settings, screw list, assembly order); `_superseded/` holds replaced STL, do not print |
| `print/transmitter/` | **transmitter (the Node TX, CSI sender; 18650 + IP5306 charger, rear USB-C charging socket, no stand)**: `*.stl`, `RLGL_node_tx_assembly.step`, `PRINT_GUIDE.md` |
| `model/` | the early parametric reference of the tower |
| `landing_peview/` | preview material for the landing page |
| `blender/web/` | **web models** of both devices (shaded GLB + .blend, previews, the preparation script); see `blender/web/README.md` |

`engineering/` at the repository root is not used for CAD.

The concept (`landing_peview`) describes two devices: the **station Signal** (HUB75 panel, speaker, battery cassette; not modelled here) and the **node Node**
(the transmitter). The receiver tower in this folder is a different design of the receiving side (a traffic light with two lenses); the node follows the concept drawings.

## Printing

Read the guide of the device you build first: `print/receiver/PRINT_GUIDE.md` or `print/transmitter/PRINT_GUIDE.md`. In short: PETG or ASA (not PLA).
Receiver: supports only under the roof of `BODY`, feet in TPU; print `REAR_COVER`, `PARTITION` and `CELL_BAR` first and fit them to the body before the long print.
Transmitter: five small printed parts; `SLEEVE` needs supports under its internal shelf and seats; fit `SLEEVE`, `BASE` and `LID` together first.

## Open items (not verified)

* Fits and tolerances: T-rails 0.1-0.2 mm per side, the partition fork (0.1 mm clearance to the charger board), M3 pilot holes.
* Optics: lens and reflector output.
* The roof skin over the ports is 0.5 mm and the wall at the handle pivot is about 0.6 mm: the two deliberately thin places.
* Holder snap: the Keystone 1042 STEP has a cradle about 18.0-18.1 mm wide, the cell is 18.5 mm (modelled as a 112 mm3 snap-fit overlap per holder).
* Wires and solder joints are drawn schematically; lengths are to be fitted on the real parts.
* Electronics here differ from the lines in `../docs/hardware/bom.md`; the lists must be reconciled before the first build.

## Licences of the model sources

Details are in `fusion/README.md`. Short version: KiCad 3D models and the Espressif models are CC-BY-SA 4.0
(KiCad with its design exception); the YD-ESP32-S3 STEP is by a GrabCAD author whose own licence is **not stated**.
Check these before publishing `RLGL_assembly.step`, `rlgl-final.f3d` or anything in `fusion/sources/`.
The printable STL files in `print/` are the project's own geometry (the shell, panels, visors, handle, lens and reflector were modelled for this project); the library models appear only as electronic parts inside the assembly files.
