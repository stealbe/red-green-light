# RED LIGHT / GREEN LIGHT

![CI](https://github.com/stealbe/red-green-light/actions/workflows/ci.yml/badge.svg?branch=dev)

The children's game "Red Light, Green Light", refereed by Wi-Fi. Players move while the light is
green and must freeze when it turns red; a motion detector built on Wi-Fi **Channel State
Information (CSI)** decides who moved. No cameras, no wearables.

The project has three parts you can use independently:

| I want to... | Go to |
|---|---|
| see how it works, in the browser, right now | [Live demo](#live-demo) |
| run the full game on my computer | [Run it locally](#run-it-locally) |
| build the real device with two ESP32 boards | [Build the device](#build-the-device) |

## Live demo

**https://stealbe.github.io/red-green-light/**

A static page with the 3D models of both devices (scroll to take them apart, part by part), an
interactive 3D room, a game you can play, and live views of a radio channel and the motion detector.
Everything runs in your browser on **simulated** data: there is no server and no real Wi-Fi
measurement. The interface is Ukrainian with an English switch. On a weak device the 3D scenes start
in economy mode or switched off, and step down by themselves if the frames come too slowly (there is a
switch under the picture).

What the demo shows and what it does not: [docs/landing-demo.md](docs/landing-demo.md).

## How it works

```
 sender (ESP32) ))) radio ((( receiver (ESP32) --USB--> backend --> game engine --> web dashboard
                    people in between                    detector     (rules A/B)    + traffic light
                    disturb the channel                  still/move
```

1. A **sender** board transmits small packets about 100 times a second.
2. A **receiver** board measures CSI for every packet: how the room changed the signal on 64
   subcarriers. A person moving between the boards changes that pattern.
3. The **backend** calibrates on the empty room, then scores how much the pattern fluctuates and
   reports `still`, `move` or `unknown` (it does not guess in between).
4. The **game engine** turns that into rounds. Mode **B**: one participant or a zone, the host
   confirms the finish. Mode **A**: two to four players, individual elimination and finish.

Honest status of the sensing: the thresholds were tuned on a synthetic model and checked against a
ray-traced room simulation (NVIDIA Sionna RT), not against people in a real room. How well it works
on real hardware is **not yet measured**.

## Run it locally

### Just run it (no git, no Node.js)

Download `rlgl-host-<version>.zip` from the
[Releases page](https://github.com/stealbe/red-green-light/releases) (a few MB), unpack it and start it:

| System | How |
|---|---|
| Windows | double-click `start.cmd` |
| Linux, macOS | `./start.sh` |

The only thing it needs is [`uv`](https://docs.astral.sh/uv/) (one command, the script tells you:
`winget install --id astral-sh.uv -e` on Windows); it fetches Python 3.12 and the libraries itself on
the first start. The browser opens on the control panel at `http://127.0.0.1:8000/`. Without any
hardware it uses a built-in mock source, so the game works out of the box. For a real receiver:
`start.cmd --list-ports`, then `start.cmd --serial COM7` (`--help` lists every flag). The panel then
starts on the receiver ("Receiver (CSI)" under *Source*, next to the mock and replay sources). If the
port cannot be opened, the panel still starts, on the mock source, and shows why in yellow.

The panel listens on this computer only. `--host 0.0.0.0` opens it to the local network, **without a
password**: anyone who reaches it can start, stop and reconfigure the game (the launcher warns).

### From the sources (development)

Requirements: Git, Node.js 24, npm, uv, Python 3.12, Windows PowerShell. The repository includes the
CAD files and is large; for development only the code is needed:

```powershell
git clone --filter=blob:none --sparse https://github.com/stealbe/red-green-light.git
cd red-green-light
git sparse-checkout set apps core scripts simulation docs firmware tools .github
git switch dev
.\scripts\setup.ps1      # installs dependencies
.\scripts\dev.ps1        # starts the web app and the backend
```

(Plain `git clone` works too and also downloads `design/`, the CAD of both devices.)

| Service | URL |
|---|---|
| Web dashboard | http://localhost:5173 |
| Backend API | http://localhost:8000/api/status |
| API docs | http://localhost:8000/docs |

Copy the `.env.example` files to `.env` in `apps/web` and `apps/backend` if you want to change
settings. Never commit `.env` files.

## Build the device

Everything you need is in one place: the latest release on the
[Releases page](https://github.com/stealbe/red-green-light/releases) (an "RLGL kit"). It has four files:

| File | For |
|---|---|
| `rlgl-host-<version>.zip` | the control panel ([Just run it](#just-run-it-no-git-no-nodejs)) |
| `rlgl-csi-firmware-<version>.zip` | flashing the two boards (no ESP-IDF needed) |
| `rlgl-receiver-print-<version>.zip` | printing the receiver tower (the traffic light) |
| `rlgl-transmitter-print-<version>.zip` | printing the transmitter node |

You need **two ESP32-S3 boards** (for example ESP32-S3-DevKitC-1), two data USB cables and a PC; for
the printed enclosure, the parts in each print guide. Parts list and suppliers:
[docs/hardware/bom.md](docs/hardware/bom.md). Connections: [docs/hardware/wiring.md](docs/hardware/wiring.md).

### 1. Print the enclosure (optional for a first test)

Unpack the two `print` archives and follow `PRINT_GUIDE.md` in each: material (PETG or ASA, not PLA),
orientation, supports, screws and purchased parts. The 3D models of both devices are on the
[project page](https://stealbe.github.io/red-green-light/). The CAD sources are in [design/](design/README.md).
The boards also work on a desk without the enclosure.

### 2. Flash the boards

Unpack `rlgl-csi-firmware-<version>.zip`:

```powershell
pip install esptool
cd rlgl-csi-firmware-...\release
python flash_csi.py sender   COM5      # first board
python flash_csi.py receiver COM7      # second board
```

The script checks the checksums and the chip type, asks before erasing the board, and verifies the
result. **Flashing erases everything on the board.** Use the port labelled **UART**; if no port
appears, try another cable (some are charge-only) or install the USB-UART driver for your board.
Details are in the archive's `README.md`.

> Releases are **pre-releases**: the firmware is built in CI and has not yet been run on a board, and
> the parts have not been printed. ESP32-C5 images are experimental.

### 3. Connect it to the game

Power the sender from any USB charger, 3 to 6 m from the receiver. Plug the receiver's UART port
into the PC and start the control panel from `rlgl-host-<version>.zip` with its port:

```powershell
start.cmd --list-ports        # Windows COMx, Linux /dev/ttyUSB0 (./start.sh on Linux, macOS)
start.cmd --serial COM7
```

From the sources the same is `$env:CSI_SOURCE = "serial"; $env:CSI_SERIAL_PORT = "COM7"` before
`uv run main.py` in `apps\backend`. The panel starts on the receiver; if it shows a yellow warning
instead, the port could not be opened (wrong name, a charge-only cable, another program holds it).
Calibrate with the room empty, then play. If the port opens but nothing arrives, the two boards are
on different Wi-Fi channels. More in [docs/hardware/wiring.md](docs/hardware/wiring.md).

### 4. Optional: lights and sound

A prototype controller (red and green LEDs and a buzzer on a classic ESP32) lives in
[firmware/README.md](firmware/README.md). It is separate from the CSI receiver and is not yet
re-mapped for the S3 boards.

## For contributors

```powershell
.\scripts\check.ps1      # all local checks (lint, format, types, tests)
.\scripts\format.ps1     # format the project
```

CI runs the same checks, builds the firmware, and runs end-to-end tests in a browser. Work happens
in `dev`; stable versions are merged into `main` through pull requests. Merging to `main` also
publishes the landing page. A change under `design/print` is checked automatically (every STL must be
a closed mesh that fits a printer). **Releasing:** push a tag, for example
`git tag v0.1.3 && git push origin v0.1.3` (the version comes from the tag); CI builds the
firmware and the control panel, checks and packs the printable files and publishes one pre-release
with the four files above.

| Directory | Contents |
|---|---|
| `apps/web` | web dashboard and the landing page with the demo |
| `apps/backend` | FastAPI backend, CSI sources, hardware controller |
| `core` | shared contracts, game engine, CSI wire format, motion detector |
| `firmware` | ESP-IDF CSI sender/receiver and the controller prototype |
| `simulation` | recorded scenarios, golden traces, reference CSI data |
| `tools` | helper scripts (flashing, the control panel package, release notes) |
| `design` | CAD of both devices, printable files, the web models and their exploded view |
| `docs` | architecture, API, CSI, hardware documentation |

Start with [docs/README.md](docs/README.md); CSI specifics are in [docs/csi.md](docs/csi.md).

## Project status

Working and tested in software: the game engine (modes A and B), the coordinator, mock and replay
sources, REST and WebSocket APIs, the web dashboard, the browser demo, and the CSI chain from frame
format to detector (including serial and UDP sources). Firmware builds in CI for ESP32-S3 and
ESP32-C5.

Not yet done: measurements on real boards (frame rate, detection quality), individual tracking and
positioning on real data, and a physical build of the enclosure (the CAD model and the printable STL are ready, see [design/](design/README.md); nothing is printed or assembled yet). Roadmap: [docs/implementation.md](docs/implementation.md).
