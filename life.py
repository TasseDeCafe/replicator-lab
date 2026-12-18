"""Small two-state Macrocell reader/writer and isolated bgolly runs."""
from collections import Counter
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

Cells = set[tuple[int, int]]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(cells):
    """Fingerprint absolute live coordinates, independent of quadtree layout."""
    return hashlib.sha256(repr(sorted(cells)).encode("ascii")).hexdigest()


def bounds(cells):
    xs, ys = zip(*cells)
    return max(xs) - min(xs) + 1, max(ys) - min(ys) + 1


def read_mc(path, generation=0) -> Cells:
    """Only for this lab's small B3/S23 .mc files, with Golly's y origin."""
    header, *lines = Path(path).read_text().splitlines()
    require(header.startswith("[M2]"), "Expected M2 Macrocell data")
    gen = 0
    nodes = [None]
    for line in lines:
        if line.startswith("#G "):
            gen = int(line[3:])
        if line.startswith("#R "):
            require(line[3:] == "B3/S23", "Unexpected Life rule")
        if not line or line.startswith("#"):
            continue
        if line[0] in ".*$":
            require(set(line) <= set(".*$"), "Malformed leaf")
            pts = [(x, y) for y, row in enumerate(line.split("$"))
                   for x, ch in enumerate(row) if ch == "*"]
            require(all(x < 8 and y < 8 for x, y in pts), "Oversized leaf")
            nodes.append((3, pts))
        else:
            depth, *refs = map(int, line.split())
            require(4 <= depth <= 32 and len(refs) == 4, "Invalid node")
            half = 1 << (depth - 1)
            pts = []
            for index, ref in enumerate(refs):
                if not ref:
                    continue
                require(0 < ref < len(nodes) and nodes[ref][0] == depth - 1,
                        "Invalid child node")
                dx, dy = index % 2 * half, index // 2 * half
                pts.extend((x + dx, y + dy) for x, y in nodes[ref][1])
            nodes.append((depth, pts))
    require(gen == generation, f"Expected generation {generation}, got {gen}")
    require(len(nodes) > 1, "Empty pattern")
    half = 1 << (nodes[-1][0] - 1)
    return {(x - half, y - half + 1) for x, y in nodes[-1][1]}


def write_mc(path, cells, notes=()):
    # This fixed root is large enough for the complete May 8 family.
    leaves = {}
    for x, y in cells:
        x += 65536
        y += 65535
        require(0 <= x < 131072 and 0 <= y < 131072, "Outside lab root")
        leaves.setdefault((x // 8, y // 8), set()).add((x % 8, y % 8))

    lines = {}

    def add(text):
        return lines.setdefault(text, len(lines) + 1)

    def leaf(points):
        rows = ("".join("*" if (x, y) in points else "." for x in range(8)).rstrip(".")
                for y in range(8))
        return "$".join(rows).rstrip("$") + "$"

    group = {k: add(leaf(v)) for k, v in sorted(leaves.items())}
    for depth in range(4, 18):
        out = {}
        for (x, y), ref in group.items():
            out.setdefault((x // 2, y // 2), [0] * 4)[x % 2 + 2 * (y % 2)] = ref
        group = {k: add(" ".join(map(str, [depth, *v]))) for k, v in out.items()}
    require(set(group) == {(0, 0)}, "Bad root")
    header = ["[M2] (golly 5.1)", "#R B3/S23", *("#C " + s for s in notes)]
    Path(path).write_text("\n".join([*header, *lines, ""]))
    require(read_mc(path) == cells, "Macrocell round trip failed")


def components(cells):
    left = set(cells)
    while left:
        todo = [left.pop()]
        group = set(todo)
        while todo:
            x, y = todo.pop()
            for u in range(x - 1, x + 2):
                for v in range(y - 1, y + 2):
                    if (u, v) in left:
                        left.remove((u, v))
                        todo.append((u, v))
                        group.add((u, v))
        yield group


def tick(cells):
    counts = Counter((x + dx, y + dy) for x, y in cells
                     for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)
    return {p for p, n in counts.items() if n == 3 or (n == 2 and p in cells)}


class Engine:
    """One bounded headless job at a time. Never accesses a running GUI."""

    def __init__(self, memory=512, timeout=180):
        self.binary = shutil.which("bgolly")
        require(self.binary, "Install Golly with brew install --cask golly")
        self.memory, self.timeout = memory, timeout
        self.version = None

    def run(self, cells, ticks):
        require(ticks > 0, "Expected positive step")
        with tempfile.TemporaryDirectory(prefix="replicator-") as directory:
            seed, out = Path(directory) / "in.mc", Path(directory) / "out.mc"
            write_mc(seed, cells)
            proc = subprocess.run(
                [self.binary, "-h", "-M", str(self.memory), "-m", str(ticks),
                 "-o", str(out), str(seed)], capture_output=True, text=True,
                timeout=self.timeout, check=True,
            )
            self.version = proc.stdout.splitlines()[0]
            return read_mc(out, ticks)
