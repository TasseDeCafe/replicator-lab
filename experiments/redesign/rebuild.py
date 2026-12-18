"""Recompile the selected slow salvo and independently certify the resulting loop."""
import argparse
from itertools import accumulate
import json
from pathlib import Path

from compiler import PERIOD, WINDOWS, Plan, Recipe, decode, library
from experiments.pairs.catalog import impact
from experiments.phases.schedule import Route, _advance, _prune
from experiments.phases.search import check
from life import Engine, bounds, digest, read_mc, require, tick
from loop import LAP, Loop, gliders, normalized
from research.opening import GAPS, OPENING, ORIGINAL
from salvo import SECTIONS, TARGET, outputs

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / "results" / "w35772-p11237-3271aec1"
ARRIVALS = HERE / "arrivals.json"
TAIL = ((2184, 218, 210), (2409, 136, 103), (2411, 90, 91))
SEEDS = {
    "combined": "w35482-p11276-ec465e24",
    "ends": "w35487-p11276-a94ce70e",
    "tail": "w35767-p11216-64019575",
}


def phase_winner(loop):
    """Recover the short reference's forward lane using its own lap length."""
    seed = read_mc(BASE.with_suffix(".mc"))
    report = json.loads(BASE.with_suffix(".json").read_text())
    trim = report["trim"]
    lap = LAP - 8 * trim
    templates = {}
    for phase, cells in enumerate(loop.ne):
        key, x = normalized(cells)
        templates[key] = phase, x
    times = set()
    for elapsed in (0, 4096, lap // 2):
        state = loop.engine.run(seed, elapsed) if elapsed else seed
        for group in gliders(state, 257):
            key, x = normalized(group)
            if key in templates:
                phase, origin = templates[key]
                times.add((elapsed - phase - 4 * (x - origin)) % lap)
    times = sorted(times)
    require(loop.assemble(times, trim) == seed, "Incomplete recovery of phase winner")
    return Plan(times, trim, report["edits"])


def shorten_tail(plan, times):
    """Change three gaps, indexing the unchanged suffix by May 8 pulse number."""
    start = WINDOWS[-1][1]
    require(plan.times[start-len(times):] == [t - 8 * plan.trim for t in times[start:]],
            "Expected the original tail")
    gaps = [b - a for a, b in zip(plan.times, plan.times[1:])]
    changes = []
    for index, old, new in TAIL:
        j = index - len(times) + len(plan.times)
        require(gaps[j] == old, "Unexpected tail gap")
        gaps[j] = new
        changes.append(dict(index=index, before=[old], after=[new]))
    pulses = list(accumulate(gaps, initial=0))
    gain = plan.times[-1] - pulses[-1]
    require(gain % 8 == 0, "Loop closure")
    return Plan(pulses, plan.trim + gain // 8,
                plan.changes + [dict(tail=changes, saved_ticks=gain)])


def replay(engine, sections):
    """Check all settled states locally against the original endpoints."""
    reference = json.loads(BASE.with_suffix(".json").read_text())["phases"]
    for i, arrivals in enumerate(sections):
        cells = TARGET
        for lane, phase in arrivals:
            cells = impact(engine, cells, lane, phase)
            require(cells and tick(tick(cells)) == cells, "Unsettled state")
        require(digest(cells) == reference[i]["state_sha256"], "Wrong endpoint")
        print(f"Section {i} reached the original {len(cells)} cells in {len(arrivals)} outputs")


def schedule(times, sections):
    """Schedule an absolute lane sequence, allowing a different number of outputs."""
    book = library()
    frontier_start = len(ORIGINAL)
    saved = (sum(ORIGINAL) - sum(GAPS)) // 8 * 8
    pulses = OPENING.copy()
    changes = [dict(opening=len(OPENING), saved_ticks=saved)]
    # With a zero-cost reference, delta counts all intervals spent so far.
    zero = Recipe("origin", 0, (), 0, 0, 0)
    for window, (begin, end) in enumerate(WINDOWS):
        old = sum(r.consumed for _, r in decode(times, book, begin, end))
        tape = outputs(times, book, (begin, end))
        frontier = {times[begin-1] + 90: Route(0, [])}
        count = 0
        for i, (number, first, _, entry) in enumerate(SECTIONS):
            if number != window:
                continue
            origin = tape[first].frame + entry
            for lane, phase in sections[i]:
                color = "black" if lane % 2 else "white"
                parity = "even" if phase else "odd"
                stamp = 5 + 4 * (origin - lane)
                arrival = (f"NE {color} {parity}", 0)
                frontier = _prune(_advance(frontier, stamp, zero, [arrival], book, 0, None), 0)
                count += 1
        limit = times[end] - old * PERIOD
        route = min((v for ready, v in frontier.items() if ready <= limit),
                    key=lambda v: v.score(0))
        pulses.extend(t - saved for t in times[frontier_start:begin] + route.pulses)
        gain = PERIOD * (old - route.delta)
        changes.append(dict(window=[begin, end], saved_ticks=gain, outputs=count,
                            intervals=route.delta, removed=end-begin-len(route.pulses)))
        saved += gain
        frontier_start = end
    pulses.extend(t - saved for t in times[frontier_start:])
    return Plan(pulses, saved // 8, changes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=[*SEEDS, "all"], default="combined")
    parser.add_argument("--replay", action="store_true", help="also replay isolated arrivals")
    parser.add_argument("--verify", action="store_true", help="run the independent three-copy check")
    args = parser.parse_args()
    engine = Engine()
    loop = Loop.load(engine)
    sections = json.loads(ARRIVALS.read_text())
    if args.replay:
        replay(engine, sections)
    for mode in SEEDS if args.mode == "all" else [args.mode]:
        plan = phase_winner(loop) if mode == "tail" else schedule(loop.times, sections)
        if mode != "ends":
            plan = shorten_tail(plan, loop.times)
        seed = loop.assemble(plan.times, plan.trim)
        target = HERE / SEEDS[mode]
        report = json.loads(target.with_suffix(".json").read_text())
        require(seed == read_mc(target.with_suffix(".mc")) and
                digest(seed) == report["seed_sha256"] and plan.cycle == report["generations"],
                "Saved result did not reproduce")
        print(f"{mode} matches {bounds(seed)}, {len(seed)} cells, {plan.cycle} ticks", flush=True)
        if args.verify:
            require(check(Path("build/redesign/recheck"), engine, plan, seed,
                          dict(redesign=mode)), "Independent verification rejected seed")


if __name__ == "__main__":
    main()
