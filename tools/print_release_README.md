# RLGL @DEVICE@: files for printing @VERSION@

Source commit: `@COMMIT@` (https://github.com/stealbe/red-green-light).

| File | What it is |
|---|---|
| `*.stl` | one file per printed part, millimetres, closed meshes (checked automatically) |
| `*.step` | the whole assembly, for checking fit or importing into CAD |
| `PRINT_GUIDE.md` | **read this first**: which parts to print, how many, orientation, supports, material, screws and purchased parts, assembly order |
| `SHA256SUMS` | checksums of every file in this archive |

## Before you print

* Material: **PETG or ASA**. Not PLA: the cells and the charge module sit inside and PLA softens
  at about 55 °C.
* Several parts are in *assembly* orientation, not print orientation: the guide's table says how to
  turn each one in the slicer.
* Check the files: `sha256sum -c SHA256SUMS` (Linux, macOS) or `Get-FileHash` (Windows PowerShell).

## Status

Modelled and checked in CAD only. **Nothing has been printed or assembled yet**, so fits, supports and
the optics are untested. If something does not fit, please open an issue with a photo.
