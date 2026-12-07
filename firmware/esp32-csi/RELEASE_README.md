# RLGL CSI firmware @VERSION@

Two images per chip: **sender** (transmits ~100 packets/s) and **receiver** (measures CSI and streams
it to the PC). You need **two boards**, same chip. Each file is a complete image flashed at `0x0`
(bootloader + partition table + app).

| Folder | Chip | Status |
|---|---|---|
| `esp32s3/` | ESP32-S3 (e.g. ESP32-S3-DevKitC-1) | primary |
| `esp32c5/` | ESP32-C5 | experimental, 2.4 GHz only |

> **Status: built in CI, NOT yet validated on hardware.** Treat this as a pre-release. The
> frame rate, the 128-byte LLTF block and the detection quality are unmeasured on a real board.

> **Flashing erases everything on the board.**

## Flash

1. Install Python 3 and `pip install esptool`.
2. Plug the board in with a **data** USB cable, into the port labelled **UART** (the CP2102 bridge).
   If no serial port appears, install the USB-UART driver from the bridge manufacturer (Silicon Labs
   for CP210x) for your board revision.
3. From this folder:

```
python flash_csi.py sender   COM5      # first board
python flash_csi.py receiver COM7      # second board (add --target esp32c5 for C5)
```

The script checks `SHA256SUMS`, checks the chip type, asks for confirmation, writes, and reads back.
Manual equivalent: `python -m esptool --port COM5 write-flash 0x0 esp32s3/rlgl-csi-sender-esp32s3.bin`.

The default Wi-Fi channel is 11 on both images (they must match). To change it, rebuild with
`idf.py menuconfig` (see `firmware/esp32-csi/README.md` in the source).

## Use

Power the sender from any USB charger 3-6 m from the receiver. Connect the receiver's UART port
to the PC and start the backend with `CSI_SOURCE=serial CSI_SERIAL_PORT=<port>` (921600 baud).
Troubleshooting: `docs/hardware/wiring.md` in the source repository.
