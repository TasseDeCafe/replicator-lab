"""Finite search over equivalent block pushes and p120 collision recipes.

Based on the timing model in Ryan Russell's compile_p120_fast.py.
See data/RussellSprouts-LICENSE.txt. This implementation decodes an existing
loop and preserves the unrecognized stretches, including the gun teardown.
"""
from collections import defaultdict
from dataclasses import dataclass
from itertools import accumulate
import re

from life import require
from loop import DATA, LAP, DELAY

# Gaps between gliders, ending in the minimum wait before the next instruction.
# russellsprouts, https://conwaylife.com/forums/viewtopic.php?p=236178#p236178
PUSHES = {
    44: [109,90,93,91,90,95,91,91,138,157,96,90,120,91,97,107,90,90,93,188],
    50: [126,162,175,179,111,104,91,105,91,90],
    34: [135,93,105,126,132,92,93,116,91,90],
    24: [126,162,175,204,198,90,90,103,90,91,90],
    6: [126,162,175,135,92,90],
    19: [123,121,109,255,154,100,91,90,90],
    30: [126,162,175,204,198,90,101,99,129,196,90],
    29: [126,162,175,204,198,90,116,169,133,144,90,90],
    20: [126,162,175,204,184,163,116,95,105,90,90],
    18: [126,162,175,204,198,90,90,123,96,92,91,118,90],
    13: [108,110,138,110,91,91,191,90,91,155,111,90],
}
# Half-open, zero-based windows of pulses. Outside these ranges preserve
# every interval, allowing only a common time translation of each segment.
WINDOWS = ((212, 1060), (1065, 2016))
PERIOD = 120
MIN_GAP = 90


def best_push(distance):
    """Shortest duration for the displacement, then fewest gliders."""
    best = {0: (0, 0, ())}
    for depth in range(1, distance + 1):
        choices = []
        for amount, gaps in PUSHES.items():
            if depth - amount in best:
                ticks, count, seq = best[depth - amount]
                choices.append((ticks + sum(gaps), count + len(gaps), seq + (amount,)))
        if choices:
            best[depth] = min(choices)
    return tuple(sorted(best[distance][2], reverse=True))


@dataclass(frozen=True)
class Recipe:
    kind: str
    phase: int
    gaps: tuple[int, ...]
    wait: int
    consumed: int
    offset: int


def library():
    rows = defaultdict(list)
    for line in (DATA / "sc90b5p120-gliders.txt").read_text().splitlines():
        if not line:
            continue
        if not line[0].isdigit():
            kind = line
            continue
        if not kind.startswith("NE ") or "state:" in line:
            continue
        phase, *gaps = map(int, line.split("(")[0].strip().rstrip(",").split(","))
        wait = int(re.search(r"\((\d+)\)", line)[1])
        used = int(re.search(r"consumed: (\d+)", line)[1])
        offset = int(re.search(r"glider\(d(-?\d+)\)", line)[1])
        rows[kind].append(Recipe(kind, phase, tuple(gaps), wait, used, offset))
    return rows


def decode(times, book, begin, end):
    """Recover the original NE output operations and no-output 'swim' pulses."""
    gaps = tuple(b - a for a, b in zip(times, times[1:]))
    regular = [r for choices in book.values() for r in choices]
    i = begin
    result = []
    while i < end:
        matches = [r for r in regular if r.gaps and
                   times[i] % 8 == (5 + r.phase) % 8 and
                   gaps[i:i + len(r.gaps)] == r.gaps and
                   gaps[i + len(r.gaps)] >= r.wait]
        if not matches and times[i] % 8 == 7:
            # One pulse intercepts two gun gliders and produces no output.
            matches = [Recipe("swim", 2, (), MIN_GAP, 2, 0)]
        require(len(matches) == 1, f"Ambiguous or unknown operation at pulse {i}")
        op = matches[0]
        result.append((times[i], op))
        i += len(op.gaps) + 1
    require(i == end, "Incomplete final instruction")
    return result


@dataclass
class Path:
    delta: int  # difference from original number of gun intervals consumed
    pulses: list[int]

    def score(self, weight):
        return PERIOD * self.delta + weight * len(self.pulses), len(self.pulses)


def optimize(times, book, window, weight, arrivals=None):
    """Dynamic programming over the next available tick in the gun's frame.

    By default preserve each output's lane and parity. An optional map from
    original pulse time to (category, lane shift) pairs allows a caller to
    supply locally equivalent arrivals. Each lane shifts the target by 4 ticks.
    The local model cannot certify that all subsequent collisions are safe.
    The complete Life simulation is authoritative.
    """
    begin, end = window
    # Account for the preceding instruction's minimum separation.
    frontier = {times[begin - 1] + MIN_GAP: Path(0, [])}
    for stamp, original in decode(times, book, begin, end):
        if original.kind == "swim":
            # Remove the old wait adjustment. Reinsert only when necessary.
            frontier = {ready + 2 * PERIOD: Path(path.delta - 2, path.pulses)
                        for ready, path in frontier.items()}
            continue
        outputs = (arrivals or {}).get(stamp, [(original.kind, 0)])
        recipes = [(r, shift) for kind, shift in outputs for r in book[kind]]
        options = {}
        for ready, path in frontier.items():
            for new, shift in recipes:
                target = (stamp + new.phase - original.phase
                          + 4 * (original.offset - new.offset - shift))
                # The next phase-7 pulse can consume two gun gliders.
                # Each extra such pulse takes 96 ticks and buys 240 ticks.
                swim = ready + (7 - ready) % 8
                count = 0 if target >= ready else max(1, (swim + MIN_GAP - target + 143) // 144)
                change = new.consumed - original.consumed
                nxt = target + sum(new.gaps) + new.wait - PERIOD * change
                delta = path.delta + 2 * count + change
                size = len(path.pulses) + count + 1 + len(new.gaps)
                if nxt in options and (delta * PERIOD + weight * size, size) >= options[nxt].score(weight):
                    continue
                emitted = [swim + path.delta * PERIOD + 96 * k for k in range(count)]
                absolute = target + (path.delta + 2 * count) * PERIOD
                emitted.extend(accumulate(new.gaps, initial=absolute))
                options[nxt] = Path(delta, path.pulses + emitted)
        # Discard paths dominated in both readiness and weighted cost.
        frontier = {}
        best = (float("inf"), float("inf"))
        for nxt, option in sorted(options.items()):
            if option.score(weight) < best:
                frontier[nxt] = option
                best = option.score(weight)
    valid = [path for ready, path in frontier.items() if ready <= times[end]]
    require(valid, f"No feasible schedule for window {window}")
    return min(valid, key=lambda path: path.score(weight))


@dataclass
class Plan:
    times: list[int]
    trim: int
    changes: list[dict]

    @property
    def lap(self):
        return LAP - 8 * self.trim

    @property
    def cycle(self):
        return 2 * self.lap + DELAY


def compile_loop(times, weight, windows=WINDOWS, *, arrivals=None):
    old = PUSHES[44] * 7
    require(list(accumulate(old, initial=0)) == times[:len(old)+1], "Unknown block move")
    pushes = best_push(7 * 44)
    new = [delay for depth in pushes for delay in PUSHES[depth]]
    pulses = list(accumulate(new, initial=0))[:-1]
    # Keep whole gun periods of savings so all later phase constraints survive.
    saved = (sum(old) - sum(new)) // PERIOD * PERIOD
    edits = [dict(block_push=pushes, saved_ticks=saved, removed=len(old)-len(new))]
    cursor = len(old)
    book = library()
    for begin, end in windows:
        require(begin >= cursor, "Overlapping compiler windows")
        path = optimize(times, book, (begin, end), weight, arrivals)
        pulses.extend(t - saved for t in times[cursor:begin] + path.pulses)
        saved -= path.delta * PERIOD
        edits.append(dict(window=(begin, end), saved_ticks=-path.delta * PERIOD,
                          removed=end-begin-len(path.pulses)))
        cursor = end
    pulses.extend(t - saved for t in times[cursor:])
    require(saved >= 0 and saved % 8 == 0, "Infeasible loop duration")
    return Plan(pulses, saved // 8, edits)
