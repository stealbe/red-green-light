"""Starts the control panel for a person who just wants to use it: the API and the built web app in
one process, one port, and the browser opens by itself.

    python launcher.py                      # built-in mock source: try the game without hardware
    python launcher.py --serial COM7        # a CSI receiver on a serial port
    python launcher.py --simulated          # synthetic CSI (the same chain as with a radio, no radio)
    python launcher.py --list-ports         # which serial ports exist
    python launcher.py --port 8001 --no-browser

Settings are read when ``config`` is imported, so the flags are turned into environment variables
first and the application is imported afterwards. Development uses ``main.py`` (and Vite) instead.
"""

import argparse
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from collections.abc import Sequence
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="launcher.py",
        description="RED LIGHT / GREEN LIGHT control panel: API and web app in one process.",
    )
    source = parser.add_argument_group("CSI source (default: the built-in mock, no hardware)")
    exclusive = source.add_mutually_exclusive_group()
    exclusive.add_argument(
        "--serial", metavar="PORT", help="CSI receiver port, e.g. COM7 or /dev/ttyUSB0"
    )
    exclusive.add_argument(
        "--udp", metavar="PORT", type=int, help="listen for CSI datagrams on this UDP port"
    )
    exclusive.add_argument("--simulated", action="store_true", help="synthetic CSI, no radio")
    source.add_argument("--baud", type=int, default=921_600, help="serial speed (default 921600)")
    source.add_argument(
        "--udp-host",
        default="127.0.0.1",
        help="address for --udp; 0.0.0.0 accepts datagrams from the network",
    )
    server = parser.add_argument_group("server")
    server.add_argument(
        "--host", default="127.0.0.1", help="address to listen on (default 127.0.0.1)"
    )
    server.add_argument("--port", type=int, default=8000, help="port to listen on (default 8000)")
    server.add_argument("--no-browser", action="store_true", help="do not open the browser")
    server.add_argument("--web-dir", metavar="DIR", type=Path, help="folder with the built web app")
    parser.add_argument("--list-ports", action="store_true", help="print the serial ports and exit")
    return parser


def environment_for(args: argparse.Namespace) -> dict[str, str]:
    """The settings (``config.Settings``) that the flags stand for."""
    env = {
        "APP_ENV": "production",  # no reload, no demo-only endpoints
        "APP_HOST": args.host,
        "APP_PORT": str(args.port),
    }
    if args.serial:
        env |= {
            "CSI_SOURCE": "serial",
            "CSI_SERIAL_PORT": args.serial,
            "CSI_SERIAL_BAUD": str(args.baud),
        }
    elif args.udp is not None:
        env |= {"CSI_SOURCE": "udp", "CSI_UDP_HOST": args.udp_host, "CSI_UDP_PORT": str(args.udp)}
    elif args.simulated:
        env["CSI_SOURCE"] = "simulated"
    if args.web_dir is not None:
        env["WEB_DIR"] = str(args.web_dir.resolve())
    return env


def describe_source(args: argparse.Namespace) -> str:
    if args.serial:
        return f"CSI receiver on {args.serial} @ {args.baud} baud"
    if args.udp is not None:
        return f"CSI over UDP {args.udp_host}:{args.udp}"
    if args.simulated:
        return "synthetic CSI (simulation)"
    return "built-in mock source (no hardware)"


def list_ports() -> list[tuple[str, str]]:
    from serial.tools import list_ports as serial_ports

    return [(p.device, p.description or "") for p in sorted(serial_ports.comports())]


LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")


def url_host(host: str) -> str:
    """A host as it goes into a URL: IPv6 in brackets, a zone id's "%" escaped (RFC 6874)."""
    if ":" not in host:
        return host
    return "[" + host.replace("%", "%25") + "]"


def port_is_free(host: str, port: int) -> bool:
    family = socket.AF_INET6 if ":" in host else socket.AF_INET  # "::", "::1" are IPv6
    with socket.socket(family, socket.SOCK_STREAM) as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((host, port))
        except OSError:
            return False
    return True


def open_when_ready(url: str, health_url: str, *, timeout_s: float = 30.0) -> bool:
    """Waits until the server answers, then opens the browser. Returns False if it never did."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(health_url, timeout=1):  # noqa: S310 (our own http URL)
                return webbrowser.open(url)
        except (urllib.error.URLError, OSError):
            time.sleep(0.3)
    return False


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.list_ports:
        ports = list_ports()
        if not ports:
            print("No serial ports found. Plug the receiver in (its UART port) and try again.")
            return 0
        for device, description in ports:
            print(f"{device}\t{description}")
        return 0

    if not port_is_free(args.host, args.port):
        print(
            f"Port {args.port} on {args.host} is already in use (is the panel already running?).\n"
            f"Pick another one with --port {args.port + 1}.",
            file=sys.stderr,
        )
        return 2

    os.environ.update(environment_for(args))
    import uvicorn  # after the environment is set: importing main reads the settings

    from config import settings
    from main import app, web_app_available

    shown_host = {"0.0.0.0": "127.0.0.1", "::": "::1"}.get(args.host, args.host)  # noqa: S104
    url = f"http://{url_host(shown_host)}:{args.port}/"
    has_web = web_app_available(settings.web_dir)

    print("RED LIGHT / GREEN LIGHT control panel")
    print(f"  source : {describe_source(args)}")
    if has_web:
        print(f"  open   : {url}")
    else:
        print(f"  web app not found in {settings.web_dir}: only the API is served")
        print(f"  API    : {url}docs")
    print("  stop   : Ctrl+C\n")
    if args.host not in LOOPBACK_HOSTS:
        print(
            f"WARNING: listening on {args.host}: other machines on the network can open the panel.\n"
            "  There is no password: anyone who reaches it can start, stop and reconfigure the\n"
            "  game. Use it only on a network you trust (the default --host 127.0.0.1 is local).\n"
        )

    if has_web and not args.no_browser:
        threading.Thread(
            target=open_when_ready, args=(url, f"{url}health"), name="open-browser", daemon=True
        ).start()

    uvicorn.run(app, host=args.host, port=args.port, log_level=settings.log_level.lower())
    return 0


if __name__ == "__main__":
    sys.exit(main())
