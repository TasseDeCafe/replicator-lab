"""Generate coupled glider replacements. Only catalog generation needs C++17."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from compiler import WINDOWS, library
from life import Engine, require, tick
from loop import Loop, move
from salvo import SECTIONS, SETTLE, SW, TARGET, category, outputs

SOURCE = Path(__file__).with_name("scan.cpp")


def impact(engine, cells, lane, phase):
    x = max(x for x, _ in cells) + 45
    glider = move(tick(SW) if phase else SW, x, lane-x)
    return engine.run(cells | glider, SETTLE)


def reference(engine, windows):
    """Build the exact before/after states with Golly, independently of the filter."""
    trace = []
    for window, begin, end, entry in SECTIONS:
        ops = windows[window][begin:end]
        steps = []
        cells = TARGET
        for op in ops:
            lane = entry + ops[0].frame - op.frame
            steps.append((cells, op, lane))
            cells = impact(engine, cells, lane, op.kind.endswith("even"))
            require(cells and tick(tick(cells)) == cells, "Unsettled reference")
        trace.append((steps, cells))
    return trace


def encode(trace, radius):
    lines = []
    for i, (steps, final) in enumerate(trace):
        lines.append(f"{i} {len(steps)} {radius}")
        for cells, op, lane in steps + [(final, None, 0)]:
            phase = int(op.kind.endswith("even")) if op else 0
            points = " ".join(f"{x} {y}" for x, y in sorted(cells))
            lines.append(f"{lane} {phase} {len(cells)} {points}")
    return "\n".join(lines) + "\n"


def scan(trace, radius):
    data = encode(trace, radius)
    with tempfile.TemporaryDirectory() as work:
        binary = Path(work) / "scan"
        subprocess.run(["c++", "-std=c++17", "-O3", str(SOURCE), "-o", str(binary)],
                       check=True, timeout=60)
        result = subprocess.run([str(binary)], input=data, text=True, capture_output=True,
                                timeout=600)
        require(result.returncode == 0, f"Pair scanner failed: {result.stderr}")
    counts, matches = [], []
    for line in result.stdout.splitlines():
        tag, *values = line.split()
        row = list(map(int, values))
        if tag == "counts":
            section, first, distinct, second = row
            require(section == len(counts), "Unexpected section")
            counts.append(dict(first=first, distinct=distinct, second=second))
        else:
            require(tag == "hit" and len(row) == 7, "Unexpected scanner response")
            matches.append(row)
    require(len(counts) == len(trace), "Incomplete scan")
    return dict(radius=radius, reference_sha256=hashlib.sha256(data.encode()).hexdigest(),
                counts=counts, matches=matches)


def confirm(engine, trace, catalog):
    """Re-simulate every proposed pair before exposing it to the scheduler."""
    radius = catalog["radius"]
    data = encode(trace, radius)
    require(hashlib.sha256(data.encode()).hexdigest() == catalog["reference_sha256"],
            "Pair catalog does not match the construction states")

    def arrival(step, lane, phase):
        _, op, original_lane = step
        shift = lane - original_lane
        flip = op.kind.endswith("even") != bool(phase)
        return category(op.kind, shift, flip), shift

    pairs = defaultdict(list)
    for section, i, j, x, p, y, q in catalog["matches"]:
        require(0 <= section < len(trace), "Bad section index")
        steps, final = trace[section]
        require(0 <= i < j <= len(steps) and j-i in (2, 3), "Bad pair span")
        require(p in (0, 1) and q in (0, 1), "Bad glider phase")
        first, last = steps[i], steps[j-1]
        mid = impact(engine, first[0], x, p)
        require(mid != steps[i+1][0] and tick(tick(mid)) == mid, "Invalid intermediate state")
        target = steps[j][0] if j < len(steps) else final
        require(impact(engine, mid, y, q) == target, "Invalid pair result")
        pairs[first[1].stamp].append((last[1].stamp, arrival(first, x, p), arrival(last, y, q)))
    return pairs


def format_catalog(catalog):
    # Keep one compact row per match for legible diffs.
    rows = ",\n".join("    " + json.dumps(row) for row in catalog["matches"])
    header = {k: v for k, v in catalog.items() if k != "matches"}
    return json.dumps(header, indent=2).removesuffix("\n}") + ',\n  "matches": [\n' + rows + '\n  ]\n}\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radius", type=int, default=12)
    parser.add_argument("--output", type=Path, default=Path("build/pairs.json"))
    args = parser.parse_args()
    if not 0 <= args.radius <= 48:
        parser.error("Use a radius between 0 and 48")
    engine = Engine()
    loop = Loop.load(engine)
    book = library()
    trace = reference(engine, [outputs(loop.times, book, window) for window in WINDOWS])
    catalog = scan(trace, args.radius)
    confirm(engine, trace, catalog)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(format_catalog(catalog))
    print(f"Confirmed {len(catalog['matches'])} pairs. Wrote {args.output}")


if __name__ == "__main__":
    main()
