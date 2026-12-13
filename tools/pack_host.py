"""Packs the control panel for people who only want to run it: the built web app, the backend, the
core library and the scenarios, plus start scripts. No Node.js and no git are needed to use it.

    python tools/pack_host.py v0.1.0 [--web apps/web/dist] [--out out]

Writes ``out/rlgl-host-<version>.zip``. The web app must be built first (``npm run build`` in
apps/web); CI does that. The folder layout mirrors the repository on purpose (apps/backend,
core, simulation/scenarios): the backend's lock file refers to ``../../core``.
"""

import argparse
import hashlib
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST = ROOT / "tools" / "host"

SKIP_DIRS = {
    "__pycache__",
    ".venv",
    "tests",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
}
SKIP_FILES = {".env"}  # local settings; .env.example is kept
EXECUTABLE = {"start.sh"}


def skipped(path: Path) -> bool:
    return (
        any(part in SKIP_DIRS for part in path.parts)
        or path.name in SKIP_FILES
        or path.suffix in {".pyc", ".pyo"}
    )


def copy_tree(source: Path, target: Path) -> None:
    for item in sorted(source.rglob("*")):
        relative = item.relative_to(source)
        if item.is_dir() or skipped(relative):
            continue
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, destination)


def stage(version: str, web: Path, destination: Path) -> Path:
    """Builds the folder that goes into the archive; returns it."""
    if not (web / "index.html").is_file():
        raise SystemExit(
            f"{web} has no index.html: build the web app first (npm run build)."
        )
    root = destination / f"rlgl-host-{version}"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)

    copy_tree(ROOT / "apps" / "backend", root / "apps" / "backend")
    # the panel reports the version of the release it came in (/api/status, /docs)
    (root / "apps" / "backend" / "VERSION").write_text(version.removeprefix("v") + "\n", encoding="utf-8")
    for name in ("pyproject.toml", "README.md"):
        (root / "core").mkdir(exist_ok=True)
        shutil.copy2(ROOT / "core" / name, root / "core" / name)
    copy_tree(ROOT / "core" / "src", root / "core" / "src")
    copy_tree(ROOT / "simulation" / "scenarios", root / "simulation" / "scenarios")
    copy_tree(web, root / "web")

    for name in ("start.ps1", "start.cmd", "start.sh"):
        shutil.copy2(HOST / name, root / name)
    readme = (
        (HOST / "README.md").read_text(encoding="utf-8").replace("@VERSION@", version)
    )
    (root / "README.md").write_text(readme, encoding="utf-8")

    lines = []
    for file in sorted(root.rglob("*")):
        if file.is_file():
            digest = hashlib.sha256(file.read_bytes()).hexdigest()
            lines.append(f"{digest}  ./{file.relative_to(root).as_posix()}")
    (root / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return root


def make_zip(root: Path, archive: Path) -> None:
    archive.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
        for file in sorted(root.rglob("*")):
            if not file.is_file():
                continue
            name = f"{root.name}/{file.relative_to(root).as_posix()}"
            info = zipfile.ZipInfo.from_file(file, name)
            mode = 0o755 if file.name in EXECUTABLE else 0o644
            info.external_attr = (
                0o100000 | mode
            ) << 16  # the start script stays executable
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, file.read_bytes())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("version", help="used in the names, e.g. v0.1.0")
    parser.add_argument("--web", type=Path, default=ROOT / "apps" / "web" / "dist")
    parser.add_argument("--out", type=Path, default=ROOT / "out")
    args = parser.parse_args(argv)

    work = args.out / "_stage"
    root = stage(args.version, args.web, work)
    archive = args.out / f"rlgl-host-{args.version}.zip"
    make_zip(root, archive)
    shutil.rmtree(work)
    print(f"{archive} ({archive.stat().st_size / 1024 / 1024:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
