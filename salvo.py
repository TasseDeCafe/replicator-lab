"""Find equivalent slow-salvo arrivals and schedule them on the May 8 arm."""
import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import tempfile
import time

from compiler import PERIOD, WINDOWS, compile_loop, decode, library, optimize
from lab import write_atomic
from life import Engine, bounds, digest, require, tick, write_mc
from loop import Loop, move
from research.certify import DEPTH, FAMILY
from research.journal import fingerprint, revision
from research.opening import BLOCK, limits, stream
from research.runner import worker

# The three constructions begin on a block. Each tuple gives the window,
# half-open range of outputs (excluding swims), and first lane relative to
# that block. See experiments/salvo/README.md for the calibration.
SECTIONS = ((0, 0, 22, -5), (0, 22, 256, 4), (1, 0, 292, 4))
TARGET = {(0, 0), (0, 1), (1, 0), (1, 1)}
SW = {(0, 0), (1, 0), (1, 1), (2, -1), (2, 1)}
SETTLE = 800
TILE = 2048
SHIFTS = [(d, p) for d in range(-12, 13) for p in (0, 1)]


@dataclass(frozen=True)
class Output:
    stamp: int
    kind: str
    frame: int
    end: int
    consumed: int


def outputs(times, book, window):
    """Strip gun motion from each lane, counting the intervals spent on swims too."""
    consumed = 0
    pulse = 0
    result = []
    for stamp, recipe in decode(times, book, *window):
        pulse += 1 + len(recipe.gaps)
        frame = (stamp - 5 - recipe.phase - consumed * PERIOD) // 4 + recipe.offset
        consumed += recipe.consumed
        if recipe.kind != "swim":
            result.append(Output(stamp, recipe.kind, frame, pulse, consumed))
    return result


def category(kind, shift, flip):
    direction, color, parity = kind.split()
    if shift % 2:
        color = "white" if color == "black" else "black"
    if flip:
        parity = "even" if parity == "odd" else "odd"
    return f"{direction} {color} {parity}"


def reactions(engine, state, lane, kind):
    """Evolve 50 isolated trials in one HashLife call, including the control.

    No cell can propagate more than one square per tick. The guard keeps the
    full light cone of each input inside its tile, even for exploding reactions.
    """
    x = max(x for x, y in state) + 45
    first = move(SW, x, lane-x)
    if kind.endswith("even"):
        first = tick(first)
    phases = (first, tick(first))
    tiles = {}
    batch = set()
    for i, (shift, flip) in enumerate(SHIFTS):
        col, row = i % 8, i // 8
        tiles[col, row] = (shift, flip)
        cells = state | move(phases[flip], 0, shift)
        require(all(max(abs(u), abs(v)) + SETTLE < TILE // 2 for u, v in cells),
                "Reaction too large for isolation")
        batch.update(move(cells, TILE*col, TILE*row))
    results = {key: set() for key in SHIFTS}
    for x, y in engine.run(batch, SETTLE):
        col, row = (x + TILE//2) // TILE, (y + TILE//2) // TILE
        results[tiles[col, row]].add((x - col*TILE, y - row*TILE))
    return results


def discover(engine, windows, *, trace=None):
    arrivals = {}
    evidence = []
    for number, begin, end, entry in SECTIONS:
        ops = windows[number][begin:end]
        require(len(ops) == end-begin, "Incomplete salvo")
        origin = ops[0].frame + entry
        state = TARGET
        changes = {}
        steps = []
        for index, op in enumerate(ops, begin):
            if trace is not None:
                steps.append((state, op, origin - op.frame))
            trials = reactions(engine, state, origin - op.frame, op.kind)
            state = trials[0, 0]
            require(state and tick(tick(state)) == state, f"Unsettled reference at {op.stamp}")
            matches = [key for key, cells in trials.items() if cells == state]
            if len(matches) > 1:
                changes[index] = matches
                arrivals[op.stamp] = [(category(op.kind, d, p), d) for d, p in matches]
        if trace is not None:
            trace.append((steps, state))
        evidence.append(dict(window=number, begin=begin, end=end, sites=len(changes),
                             alternatives=sum(len(v)-1 for v in changes.values()),
                             final_population=len(state), state_sha256=digest(state),
                             choices_sha256=fingerprint(changes)))
        print(f"Window {number}, outputs {begin}..{end-1}: {len(changes)} flexible sites",
              flush=True)
    return arrivals, evidence


def near_context(loop):
    """Extract the working reader just before the last salvo, in the pulse frame."""
    start = WINDOWS[1][0]
    origin = loop.times[start] - 96
    x, y = min(loop.ne[0])
    reader = move(loop.reader, -x, -y)
    initial = reader | (stream(loop.times[:start]) - BLOCK)
    # Earlier construction signals have already left for the far end.
    near = {pt for pt in loop.engine.run(initial, origin) if pt[0] >= 0}
    return origin, near


def near_state(engine, context, pulses, op, original):
    origin, near = context
    times = [t-origin for t in pulses[:op.end]]
    require(times[0] >= 0, "Reader snapshot starts too late")
    elapsed = original.stamp - origin + 3400 + PERIOD*(op.consumed-original.consumed)
    state = engine.run(near | (stream(times) - BLOCK), elapsed)
    # Compare the entire reader side after the leftover gun stream exits.
    return {pt for pt in state if pt[0] > 0}


def schedule(loop, book, windows, context, arrivals, weight, *, pairs=None):
    """Back off a locally clean substitution if the reader fails in context."""
    window = WINDOWS[1]
    original = windows[1]
    options = dict(arrivals)
    routes = dict(pairs or {})
    exclusions = []
    for attempt in range(4):
        path = optimize(loop.times, book, window, weight, options, routes)
        following = loop.times[window[1]] + PERIOD*path.delta
        actual = outputs(path.pulses + [following], book, (0, len(path.pulses)))
        # Inside a pair the intermediate state intentionally differs. Compare
        # only at realignment points and account for any omitted outputs.
        retained = [op for op in original
                    if not any(a < op.stamp < b for a, b in path.pairs)]
        require(len(actual) == len(retained), "Unexpected output count")
        starts = {a for a, _ in path.pairs}
        points = [i for i, op in enumerate(retained) if op.stamp not in starts]

        def matches(point):
            i = points[point]
            old = retained[i]
            expected = near_state(loop.engine, context, loop.times[window[0]:],
                                  old, old)
            observed = near_state(loop.engine, context, path.pulses, actual[i], old)
            return observed == expected

        if matches(-1):
            return compile_loop(loop.times, weight, arrivals=options, pairs=routes), exclusions
        # Bisect for a mismatching prefix after a matching one. Earlier
        # differences may reconverge, so this is a heuristic, not a proof.
        lo, hi = 0, len(points)-1
        while lo < hi:
            mid = (lo + hi) // 2
            if matches(mid):
                lo = mid + 1
            else:
                hi = mid
        pos = points[lo]
        old, new = retained[pos], actual[pos]
        index = original.index(old)
        choice = (new.kind, old.frame-new.frame)
        if pos and retained[pos-1].stamp in starts:
            prev = retained[pos-1]
            first = (actual[pos-1].kind, prev.frame-actual[pos-1].frame)
            route = (old.stamp, first, choice)
            require(route in routes[prev.stamp], "Unrecognized pair in reader")
            routes[prev.stamp] = [r for r in routes[prev.stamp] if r != route]
            exclusions.append(dict(output=index, pair=route))
            continue
        require(choice != (old.kind, 0) and choice in options.get(old.stamp, []),
                f"Unresolved reader mismatch at output {index}")
        options[old.stamp] = [v for v in options[old.stamp] if v != choice]
        exclusions.append(dict(output=index, category=new.kind, shift=choice[1]))
    raise ValueError("Reader repair budget exhausted")


def optimistic_width(loop, book, windows, arrivals, pairs=None):
    """Cheapest non-overlapping cover of the reference steps, ignoring timing."""
    fixed = limits(loop.times, bounds(loop.original)[0], 30000, book=book)["fixed"]
    lowest = {k: min(r.consumed for r in recipes) for k, recipes in book.items()}
    cost = 0
    for ops in windows:
        ends = {op.stamp: i+1 for i, op in enumerate(ops)}
        best = [0] + [float("inf")] * len(ops)
        for i, op in enumerate(ops):
            choices = arrivals.get(op.stamp, [(op.kind, 0)])
            best[i+1] = min(best[i+1], best[i] + min(lowest[k] for k, _ in choices))
            for finish, first, second in (pairs or {}).get(op.stamp, ()):
                j = ends[finish]
                best[j] = min(best[j], best[i] + lowest[first[0]] + lowest[second[0]])
        cost += best[-1]
    return fixed + cost * (PERIOD // 8)


def check(directory, engine, plan, seed, metadata):
    """Export a new report only after the independent worker checks the whole seed."""
    directory.mkdir(parents=True, exist_ok=True)
    identifier = digest(seed)
    width, height = bounds(seed)
    name = f"w{width}-p{len(seed)}-{identifier[:8]}"
    with tempfile.TemporaryDirectory(dir=directory) as work:
        path = Path(work) / (name + ".mc")
        write_mc(path, seed, [
            "Experimental May 8 linear propagator with equivalent slow-salvo arrivals.",
            "Based on lumi's May 8, 2026 pattern and Ryan Russell's construction recipes.",
            "https://conwaylife.com/forums/viewtopic.php?p=228460#p228460",
            "https://github.com/RussellSprouts/shorter-snarkmaker-search",
            f"{width} x {height}, {len(seed)} starting cells, lap {plan.lap}.",
            f"Each copy moves 168 rows down after {plan.cycle} ticks.",
            f"Tested for {DEPTH} copies. This is a finite test.",
        ])
        start = time.monotonic()
        result = json.loads(worker("certify.py", work, request=dict(
            path=str(path.resolve()), family=FAMILY, trim=plan.trim,
            memory=engine.memory, timeout=engine.timeout)))
        if result["status"] == "rejected":
            print(f"Rejected {name}: {result['reason']}", flush=True)
            return False
        require(result["status"] == "verified" and result["seed_sha256"] == identifier
                and len(result["checkpoints"]) == DEPTH and result["generations"] == plan.cycle,
                f"Independent verification failed: {result}")
        mode = "pairs" if "catalog" in metadata else "salvo"
        result.update(metadata, name=name, status="passed", mode=mode, trim=plan.trim,
                      edits=plan.changes, pulses=len(plan.times),
                      seconds=round(time.monotonic()-start, 3))
        path.replace(directory / path.name)
        write_atomic(directory / (name + ".json"), json.dumps(result, indent=2) + "\n")
        print(f"Verified {name} through {DEPTH} copies", flush=True)
        return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "search"))
    parser.add_argument("--weights", nargs="+", type=int, default=[0, 60, 150])
    parser.add_argument("--pairs", type=Path, help="replay and schedule a two-glider catalog")
    parser.add_argument("--output", type=Path, default=Path("build/salvo"))
    args = parser.parse_args()
    if any(w < 0 for w in args.weights):
        parser.error("Use nonnegative weights")
    engine = Engine()
    loop = Loop.load(engine)
    book = library()
    windows = [outputs(loop.times, book, w) for w in WINDOWS]
    trace = [] if args.pairs else None
    arrivals, evidence = discover(engine, windows, trace=trace)
    pairs = {}
    extra = {}
    sources = [revision(engine), hashlib.sha256(Path(__file__).read_bytes()).hexdigest()]
    if args.pairs:
        from experiments.pairs import catalog as paired
        catalog = json.loads(args.pairs.read_text())
        pairs = paired.confirm(engine, trace, catalog)
        extra["catalog"] = dict(sha256=fingerprint(catalog), radius=catalog["radius"],
                                confirmed=sum(map(len, pairs.values())))
        sources.extend([hashlib.sha256(Path(paired.__file__).read_bytes()).hexdigest(), extra])
    floor = optimistic_width(loop, book, windows, arrivals, pairs)
    print(f"Optimistic width ignoring timing conflicts: {floor}", flush=True)
    context = near_context(loop)
    version = fingerprint(sources)
    candidates = {}
    for weight in dict.fromkeys(args.weights):
        plan, exclusions = schedule(loop, book, windows, context, arrivals, weight, pairs=pairs)
        key = tuple(plan.times)
        if key in candidates:
            candidates[key][2]["weights"].append(weight)
            continue
        seed = loop.assemble(plan.times, plan.trim)
        print(f"Weight {weight}: {bounds(seed)}, {len(seed)} cells, {plan.cycle} ticks, "
              f"reader exclusions {exclusions}", flush=True)
        metadata = dict(weights=[weight], revision=version, salvos=evidence,
                        optimistic_width=floor, reader_exclusions=exclusions, **extra)
        candidates[key] = (plan, seed, metadata)
    if args.action == "search":
        passed = [check(args.output, engine, *item) for item in candidates.values()]
        if not all(passed):
            raise SystemExit("Some candidates failed full verification.")


if __name__ == "__main__":
    main()
