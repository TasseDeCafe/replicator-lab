"""Search every oscillator phase of the May 8 constructions and verify the shortest loop."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import time

from compiler import PERIOD, WINDOWS, decode, library
from experiments.pairs import catalog as paired
from experiments.phases.schedule import MODELS, compile_loop, optimize, outputs
from lab import write_atomic
from life import Engine, bounds, digest, require, tick, write_mc
from loop import Loop
from research.certify import DEPTH, FAMILY
from research.journal import fingerprint, revision
from research.runner import worker
from salvo import SECTIONS, TARGET, category, near_context, near_state, reactions

CATALOG = Path(__file__).resolve().parents[1] / "pairs" / "r12.json"
REPAIRS = 8


def signature(cells):
    """Every cell an oscillator ever occupies, and the cells that never change."""
    after = tick(cells)
    return cells | after, cells & after


def explore(engine, windows):
    """Simulate each nearby arrival from every reachable state of every step.

    A result is kept when it settles to the tape's next state in any
    combination of oscillator phases. Returns the graph of such states, the
    tape's own before and after states, and a summary of each construction.
    """
    graph, trace, evidence = [], [], []
    for number, begin, end, entry in SECTIONS:
        ops = windows[number][begin:end]
        require(len(ops) == end-begin, "Incomplete salvo")
        origin = ops[0].frame + entry
        levels, edges, steps = [[frozenset(TARGET)]], [], []
        for op in ops:
            lane = origin - op.frame
            steps.append((set(levels[-1][0]), op, lane))
            found, links = {}, {}
            for a, state in enumerate(levels[-1]):
                trials = reactions(engine, set(state), lane, op.kind)
                if a == 0:
                    reference = trials[0, 0]
                    require(reference and tick(tick(reference)) == reference,
                            f"Unsettled reference at {op.stamp}")
                    reach, fixed = signature(reference)
                for (shift, flip), cells in trials.items():
                    if (fixed <= cells <= reach and tick(tick(cells)) == cells
                            and signature(cells) == (reach, fixed)):
                        b = found.setdefault(frozenset(cells), len(found))
                        links.setdefault(a, {}).setdefault(b, []).append(
                            (category(op.kind, shift, flip), shift))
            # The tape's own state comes first at every level.
            first = found[frozenset(reference)]
            order = {first: 0}
            for b in found.values():
                order.setdefault(b, len(order))
            levels.append(sorted(found, key=lambda cells: order[found[cells]]))
            edges.append({a: {order[b]: arrivals for b, arrivals in targets.items()}
                          for a, targets in links.items()})
        final = set(levels[-1][0])
        require(len(levels[-1]) == 1 and tick(final) == final, "A construction ends on an oscillator")
        trace.append((steps, final))
        graph.append(dict(stamps=[op.stamp for op in ops], levels=levels, edges=edges))
        evidence.append(dict(
            window=number, begin=begin, end=end, states=sum(map(len, levels)),
            most_states=max(map(len, levels)),
            arrivals=sum(len(v) for step in edges for targets in step.values() for v in targets.values()),
            final_population=len(final), state_sha256=digest(final), edges_sha256=fingerprint(edges)))
        print(f"Window {number}, outputs {begin}..{end-1}: up to {evidence[-1]['most_states']} "
              f"phase states, {evidence[-1]['arrivals']} arrivals", flush=True)
    return graph, trace, evidence


def shape(cells):
    if not cells:
        return frozenset()
    x, y = min(x for x, _ in cells), min(y for _, y in cells)
    return frozenset((u-x, v-y) for u, v in cells)


class Reader:
    """Compare the working reader side with the tape after near-end outputs."""

    def __init__(self, loop, book, windows, graph):
        self.loop, self.book = loop, book
        self.context = near_context(loop)
        self.original = windows[1]
        self.index = {op.stamp: i for i, op in enumerate(self.original)}
        self.levels = graph[2]["levels"]
        self.expected = {}

    def reference(self, old):
        if old.stamp not in self.expected:
            self.expected[old.stamp] = near_state(
                self.loop.engine, self.context, self.loop.times[WINDOWS[1][0]:], old, old)
        return self.expected[old.stamp]

    def first_mismatch(self, path):
        """Bisect for an output where the reader side stops matching the plan.

        Outside a pair the settled construction may differ from the tape only
        by the planned oscillator phases. Earlier differences may reconverge,
        so this is a heuristic, not a proof.
        """
        window = WINDOWS[1]
        following = self.loop.times[window[1]] + PERIOD*path.delta
        actual = outputs(path.pulses + [following], self.book, (0, len(path.pulses)))
        retained = [op for op in self.original
                    if not any(a < op.stamp < b for a, b in path.pairs)]
        require(len(actual) == len(retained), "Unexpected output count")
        states = path.states()
        starts = {a for a, _ in path.pairs}
        points = [i for i, op in enumerate(retained) if op.stamp not in starts]

        def matches(point):
            old = retained[points[point]]
            level = self.levels[self.index[old.stamp] + 1]
            planned = shape(set(level[states[old.stamp]]) ^ set(level[0]))
            observed = near_state(self.loop.engine, self.context, path.pulses,
                                  actual[points[point]], old)
            return shape(observed ^ self.reference(old)) == planned

        if matches(-1):
            return None
        lo, hi = 0, len(points)-1
        while lo < hi:
            mid = (lo + hi) // 2
            if matches(mid):
                lo = mid + 1
            else:
                hi = mid
        return points[lo], actual, retained


def schedule(loop, reader, graph, pairs, weight, model="all"):
    """Back off arrivals that fail in the working reader, then compile the loop."""
    banned, banned_pairs, exclusions = {}, set(), []
    for attempt in range(REPAIRS):
        path = optimize(loop.times, reader.book, WINDOWS[1], weight, graph, pairs,
                        banned, banned_pairs, model)
        found = reader.first_mismatch(path)
        if found is None:
            plan, _ = compile_loop(loop.times, weight, graph, pairs, banned, banned_pairs, model)
            return plan, exclusions
        pos, actual, retained = found
        old, new = retained[pos], actual[pos]
        choice = (new.kind, old.frame-new.frame)
        index = reader.index[old.stamp]
        ends = {b: a for a, b in path.pairs}
        if old.stamp in ends:
            prev = retained[pos-1]
            first = (actual[pos-1].kind, prev.frame-actual[pos-1].frame)
            banned_pairs.add((prev.stamp, old.stamp, first, choice))
            exclusions.append(dict(output=index, pair=(old.stamp, first, choice)))
        else:
            banned.setdefault(old.stamp, set()).add(choice)
            exclusions.append(dict(output=index, category=new.kind, shift=choice[1]))
    raise ValueError("Reader repair budget exhausted")


def floor_width(loop, plan, graph, book):
    """Width if every step used its cheapest reachable arrival, ignoring timing and pairs."""
    lowest = {kind: min(r.consumed for r in recipes) for kind, recipes in book.items()}
    floor = sum(min(lowest[kind] for targets in step.values() for arrivals in targets.values()
                    for kind, _ in arrivals)
                for section in graph for step in section["edges"])
    tape = sum(r.consumed for window in WINDOWS for _, r in decode(loop.times, book, *window))
    spent = tape - sum(edit["saved_ticks"] for edit in plan.changes[1:]) // PERIOD
    width = bounds(loop.original)[0] - plan.trim
    return width - (spent - floor) * (PERIOD // 8), spent, floor


def check(directory, engine, plan, seed, metadata):
    """Export a new report only after the independent worker checks the whole seed."""
    directory.mkdir(parents=True, exist_ok=True)
    identifier = digest(seed)
    width, height = bounds(seed)
    name = f"w{width}-p{len(seed)}-{identifier[:8]}"
    with tempfile.TemporaryDirectory(dir=directory) as work:
        path = Path(work) / (name + ".mc")
        write_mc(path, seed, [
            "Experimental May 8 linear propagator with phase-shifted slow-salvo arrivals.",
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
        result.update(metadata, name=name, status="passed", mode="phases", trim=plan.trim,
                      edits=plan.changes, pulses=len(plan.times),
                      seconds=round(time.monotonic()-start, 3))
        path.replace(directory / path.name)
        write_atomic(directory / (name + ".json"), json.dumps(result, indent=2) + "\n")
        print(f"Verified {name} through {DEPTH} copies", flush=True)
        return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "search"))
    parser.add_argument("--weights", nargs="+", type=int, default=[0, 60, 150, 250])
    parser.add_argument("--states", choices=MODELS, default="all",
                        help="tape phases only, the tape or all of it one tick later, or every state")
    parser.add_argument("--pairs", type=Path, default=CATALOG, help="two-glider catalog to schedule")
    parser.add_argument("--output", type=Path, default=Path("build/phases"))
    args = parser.parse_args()
    if any(w < 0 for w in args.weights):
        parser.error("Use nonnegative weights")
    engine = Engine()
    loop = Loop.load(engine)
    book = library()
    windows = [outputs(loop.times, book, w) for w in WINDOWS]
    graph, trace, evidence = explore(engine, windows)
    catalog = json.loads(args.pairs.read_text())
    pairs = paired.confirm(engine, trace, catalog)
    extra = dict(sha256=fingerprint(catalog), radius=catalog["radius"],
                 confirmed=sum(map(len, pairs.values())))
    here = Path(__file__).resolve().parent
    sources = [revision(engine), extra, args.states,
               *(hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in (here / "search.py", here / "schedule.py", Path(paired.__file__),
                           here.parents[1] / "salvo.py"))]
    version = fingerprint(sources)
    reader = Reader(loop, book, windows, graph)
    candidates = {}
    for weight in dict.fromkeys(args.weights):
        plan, exclusions = schedule(loop, reader, graph, pairs, weight, args.states)
        key = tuple(plan.times)
        if key in candidates:
            candidates[key][2]["weights"].append(weight)
            continue
        seed = loop.assemble(plan.times, plan.trim)
        floor, spent, least = floor_width(loop, plan, graph, book)
        print(f"Weight {weight}: {bounds(seed)}, {len(seed)} cells, {plan.cycle} ticks, "
              f"{spent} gun intervals against a floor of {least}, reader exclusions {exclusions}",
              flush=True)
        metadata = dict(weights=[weight], revision=version, states=args.states, phases=evidence,
                        floor_width=floor, reader_exclusions=exclusions, catalog=extra)
        candidates[key] = (plan, seed, metadata)
    if args.action == "search":
        passed = [check(args.output, engine, *item) for item in candidates.values()]
        if not all(passed):
            raise SystemExit("Some candidates failed full verification.")


if __name__ == "__main__":
    main()
