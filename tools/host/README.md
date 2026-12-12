# RLGL control panel @VERSION@

The game, its host dashboard and the backend in one folder: no git, no Node.js, nothing to build.
Only [`uv`](https://docs.astral.sh/uv/) is needed; it fetches Python 3.12 and the libraries itself.

## Start

| System | How |
|---|---|
| Windows | double-click `start.cmd` (or `.\start.ps1` in PowerShell) |
| Linux, macOS | `./start.sh` |

The browser opens at `http://127.0.0.1:8000/`. Stop with `Ctrl+C` in the window.

* **First start:** if `uv` is missing the script says how to install it
  (Windows: `winget install --id astral-sh.uv -e`, then open a new terminal). The first run
  downloads Python and the libraries, about a minute or two; later starts are instant. It needs the
  internet only for that first run.
* **Windows may warn** about a script downloaded from the internet. If you trust it, right-click the
  zip *before* unpacking → Properties → Unblock, or run
  `Get-ChildItem -Recurse . | Unblock-File` in PowerShell inside the folder.

## Without hardware, and with it

Out of the box the panel runs on a built-in mock source: you can play the whole game and see the
dashboard. For a real radio, plug in the receiver's **UART** port and give its name:

```
start.cmd --list-ports                 # which ports exist (Windows: COM7, Linux: /dev/ttyUSB0)
start.cmd --serial COM7                # the CSI receiver (flash the boards first, see the kit)
start.cmd --simulated                  # synthetic CSI: the same chain as with a radio, but no radio
start.cmd --udp 5005                   # CSI datagrams on a UDP port
start.cmd --port 8001 --no-browser     # another port, do not open the browser
```

On Linux/macOS use `./start.sh` instead of `start.cmd`. `--help` lists every flag.

The panel starts on the source you gave it: under *Source* it appears as "Receiver (CSI)" (serial,
UDP) or "Synthetic CSI", next to the mock and replay sources. If it cannot be opened (wrong port, a
charge-only cable, another program holds the port), the panel starts anyway, on the mock source, and
shows the reason in yellow. With `--udp` and nothing sending, that takes about 15 s.

## On the network

By default the panel is reachable from this computer only (`--host 127.0.0.1`). `--host 0.0.0.0`
lets phones and other computers on the network open it, **without a password**: anyone who reaches
it can start, stop and reconfigure the game, so use it on a network you trust (the launcher warns).
Web pages from other sites cannot read the game from your browser: the live event stream only
accepts the panel's own pages.

## What is in the folder

| Path | What |
|---|---|
| `web/` | the built dashboard |
| `apps/backend/` | the API and the game server (Python) |
| `core/` | the game engine and the CSI detector (Python) |
| `simulation/scenarios/` | recorded scenarios for the replay source |

The sources, tests and the CAD are in the repository: https://github.com/stealbe/red-green-light

## Status

Pre-release. The simulated and recorded sources are tested. The path from a real receiver (serial
port) is tested with simulated data only: it has not run against a real board yet.
