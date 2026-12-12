**RLGL kit @VERSION@**: the control panel and everything to build one set, in four files. This is a
**pre-release**: see [Status](#status) before you spend money or filament.

| File | What is in it | You need it to |
|---|---|---|
| `rlgl-host-@VERSION@.zip` | the control panel: the built web app, the backend, start scripts (a few MB, no git, no Node.js) | **run the game and the dashboard** on your computer, with or without boards |
| `rlgl-csi-firmware-@VERSION@.zip` | ready-to-flash images for ESP32-S3 (main) and ESP32-C5 (experimental), the flash script, checksums | put the firmware on the **sender** and the **receiver** boards |
| `rlgl-receiver-print-@VERSION@.zip` | STL files, assembly STEP, print guide for the **receiver tower** (the traffic light) | print and assemble the tower |
| `rlgl-transmitter-print-@VERSION@.zip` | STL files, assembly STEP, print guide for the **transmitter node** | print and assemble the node |

## How to use it

0. **Just look first.** Install [`uv`](https://docs.astral.sh/uv/) once (`winget install --id astral-sh.uv -e`),
   unpack `rlgl-host`, double-click `start.cmd` (Linux, macOS: `./start.sh`). The browser opens on the
   panel with a built-in mock source: no boards needed.
1. **Print.** Unpack the two `print` archives and follow `PRINT_GUIDE.md` in each: material (PETG or
   ASA, not PLA), orientation, supports, screws and the parts to buy. The overall parts list is in
   [docs/hardware/bom.md](https://github.com/stealbe/red-green-light/blob/dev/docs/hardware/bom.md).
2. **Flash.** Unpack the firmware archive, `pip install esptool`, then
   `python flash_csi.py sender COM5` and `python flash_csi.py receiver COM7` (one board each; flashing
   erases the board). `README.md` in the archive has the details.
3. **Run.** Connect the receiver to the PC and start the panel with
   `start.cmd --serial COM7` (`start.cmd --list-ports` shows the ports); see the
   [project README](https://github.com/stealbe/red-green-light#build-the-device).

Each archive has a `SHA256SUMS` file for its contents, and GitHub shows the checksum of every file
on this page.

## Status

* **Firmware:** built in CI for ESP32-S3 and ESP32-C5; **never run on a real board**, so the CSI rate and
  detection quality are unmeasured. ESP32-C5 images are experimental.
* **Printable files:** modelled and checked in CAD (closed meshes, sizes); **never printed or
  assembled**, so fits, supports and the optics are untested.

Source commit: `@COMMIT@`.
