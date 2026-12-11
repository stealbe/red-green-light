"""Checks the printable files in design/print before they are published.

    python tools/check_print_files.py [design/print] [--summary FILE]

For every STL (the _superseded folders are skipped) it verifies that the file parses, that its
size is plausible for a desktop printer, and that the mesh is closed: every edge belongs to exactly
two triangles (the print guides promise "0 open / non-manifold edges"). Each device folder must also
hold a PRINT_GUIDE.md and an assembly STEP. Exit code 1 on any problem; a Markdown table is written to
--summary (GitHub's job summary) when given.
"""

import struct
import sys
from collections import Counter
from pathlib import Path

MAX_SIDE_MM = 250.0  # a part longer than this does not fit most printers
MIN_SIDE_MM = 0.3
QUANTUM = 10_000  # vertices are matched at 0.0001 mm


def read_triangles(path: Path) -> list[tuple[float, ...]]:
    data = path.read_bytes()
    if data[:5].lower() == b"solid" and b"facet" in data[:400]:
        raise ValueError("ASCII STL: export binary STL (smaller and unambiguous)")
    if len(data) < 84:
        raise ValueError("too short for a binary STL")
    count = struct.unpack_from("<I", data, 80)[0]
    if len(data) != 84 + 50 * count:
        raise ValueError(f"size {len(data)} does not match {count} triangles")
    # each record: normal (3 floats), three vertices (9 floats), 2 attribute bytes = 50 bytes
    return [values[3:12] for values in struct.iter_unpack("<12fH", data[84:])]


def analyse(path: Path) -> tuple[int, tuple[float, float, float], int, int]:
    triangles = read_triangles(path)
    if not triangles:
        raise ValueError("no triangles")
    xs, ys, zs = ([] for _ in range(3))
    edges: Counter[tuple[tuple[int, int, int], tuple[int, int, int]]] = Counter()
    for t in triangles:
        corners = [tuple(round(c * QUANTUM) for c in t[i : i + 3]) for i in (0, 3, 6)]
        xs += t[0::3]
        ys += t[1::3]
        zs += t[2::3]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            p, q = corners[a], corners[b]
            if p != q:
                edges[(p, q) if p < q else (q, p)] += 1
    size = (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
    open_edges = sum(1 for n in edges.values() if n == 1)
    bad_edges = sum(1 for n in edges.values() if n > 2)
    return len(triangles), size, open_edges, bad_edges


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    summary_path = None
    if "--summary" in sys.argv:
        summary_path = Path(sys.argv[sys.argv.index("--summary") + 1])
        args = [a for a in args if a != str(summary_path)]
    root = Path(args[0] if args else "design/print")
    problems: list[str] = []
    rows: list[str] = []

    devices = sorted(
        p for p in root.iterdir() if p.is_dir() and not p.name.startswith("_")
    )
    if not devices:
        print(f"no device folders in {root}")
        return 1
    for device in devices:
        if not (device / "PRINT_GUIDE.md").is_file():
            problems.append(f"{device.name}: PRINT_GUIDE.md is missing")
        if not list(device.glob("*.step")):
            problems.append(f"{device.name}: no assembly STEP")
        stls = sorted(device.glob("*.stl"))
        if not stls:
            problems.append(f"{device.name}: no STL files")
        for stl in stls:
            try:
                n, size, open_edges, bad_edges = analyse(stl)
            except ValueError as error:
                problems.append(f"{device.name}/{stl.name}: {error}")
                rows.append(f"| {device.name} | `{stl.name}` | | | | ✗ {error} |")
                continue
            notes = []
            if open_edges or bad_edges:
                notes.append(f"{open_edges} open, {bad_edges} non-manifold edges")
            if max(size) > MAX_SIDE_MM:
                notes.append(f"{max(size):.0f} mm long")
            if min(size) < MIN_SIDE_MM:
                notes.append(f"{min(size):.2f} mm thin")
            if notes:
                problems.append(f"{device.name}/{stl.name}: " + "; ".join(notes))
            dims = " × ".join(f"{s:.1f}" for s in size)
            rows.append(
                f"| {device.name} | `{stl.name}` | {n:,} | {dims} | "
                f"{stl.stat().st_size / 1024:.0f} | {'✗ ' + '; '.join(notes) if notes else '✓'} |"
            )
            plain = dims.replace("×", "x")  # the Windows console cannot print the sign
            print(
                f"{'FAIL' if notes else 'ok  '} {device.name}/{stl.name}: {n} triangles, {plain} mm"
            )

    if summary_path:
        header = (
            "### Printable files\n\n| device | file | triangles | size, mm | KB | closed mesh, fits |\n"
            "|---|---|---:|---|---:|---|\n"
        )
        footer = "\n" + (
            "**All files are fine.**"
            if not problems
            else "**Problems:**\n\n" + "\n".join(f"- {p}" for p in problems)
        )
        with summary_path.open("a", encoding="utf-8") as handle:
            handle.write(header + "\n".join(rows) + "\n" + footer + "\n")
    for p in problems:
        print(f"PROBLEM: {p}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
