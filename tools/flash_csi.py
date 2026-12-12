"""Flash an RLGL CSI image onto a board with esptool (pip install esptool).

    python flash_csi.py sender   COM5
    python flash_csi.py receiver COM7 --target esp32s3

It verifies SHA256SUMS, checks that the connected chip matches --target, asks before erasing, and
reads the image back to verify. Run it from the unpacked release folder.
"""

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHIPS = {"esp32s3": "ESP32-S3", "esp32c5": "ESP32-C5"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_sums(image: Path) -> None:
    sums = HERE / "SHA256SUMS"
    if not sums.exists():
        sys.exit("SHA256SUMS is missing: do not flash an unverified image.")
    wanted = {}
    for line in sums.read_text().splitlines():
        digest, _, name = line.partition("  ")
        wanted[name.strip().removeprefix("./")] = digest
    key = image.relative_to(HERE).as_posix()
    if wanted.get(key) != sha256(image):
        sys.exit(f"Checksum mismatch for {key}: the file is damaged or was modified.")
    print(f"checksum ok: {key}")


def esptool(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "esptool", *args],
        text=True,
        capture_output=True,
        check=False,
    )


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("role", choices=["sender", "receiver"])
    p.add_argument("port", help="COM7 or /dev/ttyUSB0 (the board's UART port)")
    p.add_argument("--target", choices=sorted(CHIPS), default="esp32s3")
    p.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    a = p.parse_args()

    image = HERE / a.target / f"rlgl-csi-{a.role}-{a.target}.bin"
    if not image.exists():
        sys.exit(f"Image not found: {image}")
    verify_sums(image)

    info = esptool("--port", a.port, "chip-id")
    if info.returncode != 0:
        sys.exit(f"Cannot talk to the board on {a.port}:\n{info.stdout}{info.stderr}")
    if CHIPS[a.target] not in info.stdout:
        sys.exit(f"The board on {a.port} is not an {CHIPS[a.target]}:\n{info.stdout}")

    print(
        f"\nWill ERASE and write the {a.role.upper()} image to the {CHIPS[a.target]} on {a.port}."
    )
    if not a.yes and input("Type YES to continue: ").strip() != "YES":
        sys.exit("Cancelled, nothing was written.")

    done = esptool(
        "--port", a.port, "--baud", "460800", "write-flash", "0x0", str(image)
    )
    print(done.stdout[-1500:])
    if done.returncode != 0:
        sys.exit(done.stderr or "Flashing failed.")
    check = esptool("--port", a.port, "verify-flash", "0x0", str(image))
    print(check.stdout[-400:])
    if check.returncode != 0:
        sys.exit("Verification failed: flash again.")
    print(f"\nDone: {a.role} flashed and verified. Unplug/replug the board.")


if __name__ == "__main__":
    main()
