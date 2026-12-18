"""Reorder disjoint construction steps, simulating each transition in Life."""
from collections import defaultdict
import ctypes
from functools import lru_cache
from itertools import permutations
import json
from pathlib import Path
import subprocess
import tempfile

from compiler import MIN_GAP, PERIOD, WINDOWS, decode, library
from experiments.phases.schedule import swims
from experiments.phases.search import CATALOG, explore
from experiments.redesign.rebuild import ARRIVALS, HERE, schedule, shorten_tail
from life import Engine, bounds, digest, require, tick
from loop import Loop, move
from salvo import SECTIONS, outputs


def make_filter(binary):
    subprocess.run(["c++", "-std=c++17", "-O3", "-shared", "-fPIC",
                    str(HERE / "filter.cpp"), "-o", str(binary)], check=True)
    run = ctypes.CDLL(str(binary)).impact
    pointer = ctypes.POINTER(ctypes.c_int)
    run.argtypes = [pointer, ctypes.c_int, ctypes.c_int, ctypes.c_int, pointer, ctypes.c_int]
    capacity = 4096
    out = (ctypes.c_int * (capacity * 2))()

    @lru_cache(1024)
    def coords(state):
        return (ctypes.c_int * (len(state)*2))(*(v for xy in sorted(state) for v in xy))

    @lru_cache(12000)
    def hit(state, lane, phase):
        n = run(coords(state), len(state), lane, phase, out, capacity)
        require(n >= 0, "Reaction exceeds filter capacity")
        return frozenset(zip(out[:2*n:2], out[1:2*n:2]))

    return hit


@lru_cache(10000)
def signature(state):
    other = frozenset(tick(state))
    return state | other, state & other


def prefix(mask):
    """Number of consecutive finished operations starting at zero."""
    return ((mask + 1) & ~mask).bit_length() - 1


def reorder(section, steps, radius, hit):
    levels = section["levels"]
    original = [row[0] for row in levels]
    shapes = [signature(state) for state in original]
    changes = [(a ^ x, b ^ y) for (a, b), (x, y) in zip(shapes, shapes[1:])]
    footprints = [a | b for a, b in changes]
    choices = []
    for (_, _, lane), edges in zip(steps, section["edges"]):
        choices.append({(lane + shift, int(kind.endswith("even")))
                        for row in edges.values() for options in row.values()
                        for kind, shift in options})

    # The mask proposes orders only. Each graph vertex records the exact
    # state, so routes can safely meet even with different histories.
    graph = defaultdict(lambda: defaultdict(set))
    active = {(0, original[0])}
    for i in range(len(steps)):
        future = set()
        for mask, state in active:
            reach, fixed = signature(state)
            skipped = set()
            for j in range(prefix(mask), min(len(steps), i + radius + 1)):
                if mask & (1 << j):
                    continue
                new = mask | (1 << j)
                allowed = skipped.isdisjoint(footprints[j])
                skipped.update(footprints[j])
                if not allowed or prefix(new) < i + 1 - radius:
                    continue
                a, b = changes[j]
                target = reach ^ a, fixed ^ b
                for lane, phase in choices[j]:
                    after = hit(state, lane, phase)
                    if after and signature(after) == target:
                        future.add((new, after))
                        graph[i, state][i+1, after].add((lane, phase))
        require(((1 << (i+1))-1, original[i+1]) in future, "Lost original path")
        active = future
    return graph


def detours(graph, levels, rows, hit):
    """Replay proposed pairs and triples from every original phase state."""
    for start, end, *args in rows:
        for state in levels[start]:
            for flip in range(2):
                route = []
                source = start, state
                for lane, phase in zip(args[::2], args[1::2]):
                    result = hit(source[1], lane, phase ^ flip)
                    if not result:
                        break
                    route.append((source, (lane, phase ^ flip), result))
                    source = source[0]+1, result
                else:
                    if source[1] in levels[end]:
                        for k, (u, arrival, cells) in enumerate(route):
                            level = end if k == len(route)-1 else u[0]+1
                            graph[u][level, cells].add(arrival)


def trim(graph, levels):
    """Retain only edges leading to the required final structure."""
    live = {(len(levels)-1, levels[-1][0])}
    for u in sorted(graph, key=lambda source: -source[0]):
        for v in list(graph[u]):
            if v not in live:
                del graph[u][v]
        if graph[u]:
            live.add(u)
        else:
            del graph[u]


def move_blocks(graph, levels, cuts, hit):
    """Permute whole moves between clean block states. Replay every shifted edge."""
    fixed = levels[cuts[0]][0] & levels[cuts[-1]][0]

    def position(i):
        block = levels[i][0] - fixed
        require(len(block) == 4 and bounds(block) == (2, 2), "Expected a movable block")
        return min(block)

    moves = list(zip(cuts, cuts[1:]))
    local = {(a, b): [(u, v, tuple(choices)) for u, row in graph.items()
                      if a <= u[0] < b for v, choices in row.items() if v[0] <= b]
             for a, b in moves}
    for order in permutations(moves):
        if order == tuple(moves):
            continue
        start = cuts[0]
        x, y = position(start)
        for a, b in order:
            sx, sy = position(a)
            dx, dy = x-sx, y-sy

            def shifted(node):
                i, cells = node
                return start+i-a, frozenset(move(cells-fixed, dx, dy) | fixed)

            for old, new, options in local[a, b]:
                u, v = shifted(old), shifted(new)
                for k, phase in options:
                    lane = k + dx + dy
                    if hit(u[1], lane, phase) == v[1]:
                        graph.setdefault(u, {}).setdefault(v, set()).add((lane, phase))
            start += b-a
            ex, ey = position(b)
            x, y = ex+dx, ey+dy
        require((x, y) == position(cuts[-1]), "Block moved to the wrong destination")


# Prefix tests of the live reader identified these two source-state/arrival
# combinations after reordering the near block moves. Keep other phases.
REPAIRS = {
    (17, 26, 1): "110a530f4df9413625cd34e56acf8e7d397e98b848814d05194395be55509350",
    (27, 20, 1): "71cd7a7acb68a7624f5bc5a89a912ea5bd8fc11a58b3f598996bd08e8fdbed0c",
}


def refine(i, graph, levels, hit):
    trim(graph, levels)
    if i == 1:
        move_blocks(graph, levels, [0, 10, 19, 28], hit)
        move_blocks(graph, levels, [215, 221, 230, 234], hit)
    if i == 2:
        move_blocks(graph, levels, [0, 10, 20, 29, 37], hit)
        for (index, cells), row in graph.items():
            for (j, lane, phase), fingerprint in REPAIRS.items():
                if j == index and digest(cells) == fingerprint:
                    for choices in row.values():
                        choices.discard((lane, phase))
    trim(graph, levels)


def optimize(graph, levels, frontier, origin, book, exclude):
    """Minimize intervals then pulse count at each state and readiness time."""
    @lru_cache(None)
    def options(lane, phase):
        color = "black" if lane % 2 else "white"
        parity = "even" if phase else "odd"
        result = []
        for r in book[f"NE {color} {parity}"]:
            if r.consumed <= 5:
                start = 5 + r.phase + 4*(origin - lane - r.offset)
                free = start + sum(r.gaps) + r.wait - PERIOD*r.consumed
                result.append((start, free, r.consumed, len(r.gaps)+1))
        return result

    finish = len(levels)-1, levels[-1][0]
    order = sorted(graph, key=lambda u: (u[0], sorted(u[1])))
    live = {finish}
    for u in reversed(order):
        if any(v in live for v in graph[u]):
            live.add(u)
    pending = {(0, levels[0][0]): frontier}
    for u in order:
        if u not in pending:
            continue
        paths = pending.pop(u)
        best = (float("inf"), 0)
        for ready in sorted(paths):
            spent, size, trail = paths[ready]
            if (spent, size) >= best:
                continue
            best = spent, size
            for v, arrivals in graph[u].items():
                if v not in live:
                    continue
                new = pending.setdefault(v, {})
                for lane, phase in sorted(arrivals):
                    if (u[0], lane, phase) == exclude:
                        continue
                    for start, free, cost, count in options(lane, phase):
                        extra, offsets = ((0, ()) if start >= ready else
                                          swims(ready % 8, ready - start, 0))
                        score = spent + cost + extra, size + count + len(offsets)
                        if free not in new or score < new[free][:2]:
                            new[free] = (*score, (trail, [lane, phase]))
    return pending[finish]


def search(times, book, sections, trace, hit, radii=(8, 11, 15)):
    rows = json.loads(CATALOG.read_text())["matches"] + json.loads(
        (HERE / "triples.json").read_text())
    result = []
    for window, (begin, end) in enumerate(WINDOWS):
        frontier = {times[begin-1] + MIN_GAP: (0, 0, None)}
        for i, (number, _, _, entry) in enumerate(SECTIONS):
            if window != number:
                continue
            steps = trace[i][0]
            levels = sections[i]["levels"]
            graph = reorder(sections[i], steps, radii[i], hit)
            print(f"Section {i} has {len(graph)} source states before detours", flush=True)
            detours(graph, levels, [r[1:] for r in rows if r[0] == i], hit)
            refine(i, graph, levels, hit)
            # Known operating-speed failure in the reader, including inside pairs.
            exclude = (18, steps[18][2]+1, 1) if i == 2 else None
            origin = steps[0][1].frame + entry
            frontier = optimize(graph, levels, frontier, origin, book, exclude)
            del graph
        old = sum(r.consumed for _, r in decode(times, book, begin, end))
        limit = times[end] - old*PERIOD
        cost, count, history = min((v for a, v in frontier.items() if a <= limit),
                                   key=lambda v: v[:2])
        arrivals = []
        while history:
            history, choice = history
            arrivals.append(choice)
        arrivals.reverse()
        if window == 0:
            split = SECTIONS[0][2]
            result.extend([arrivals[:split], arrivals[split:]])
        else:
            result.append(arrivals)
        print(f"Window {window} uses {cost} intervals and {count} pulses", flush=True)
    return result


def main():
    engine = Engine()
    loop = Loop.load(engine)
    book = library()
    windows = [outputs(loop.times, book, window) for window in WINDOWS]
    sections, trace, _ = explore(engine, windows)
    with tempfile.TemporaryDirectory() as tmp:
        result = search(loop.times, book, sections, trace, make_filter(Path(tmp)/"filter.so"))
    plan = shorten_tail(schedule(loop.times, result), loop.times)
    seed = loop.assemble(plan.times, plan.trim)
    print(f"Prediction {bounds(seed)}, {len(seed)} cells, {plan.cycle} ticks")
    require(result == json.loads(ARRIVALS.read_text()), "Changed arrival selection")


if __name__ == "__main__":
    main()
