"""Recompile the shortest loop here from its list of construction gliders.

route.json holds, for each construction glider group, the recipe number, the
lane and phase of its first glider, and the times (in ticks after the gun
stream starts, swims excluded) at which it may and does start.
"""
import argparse
from itertools import accumulate
import json
from pathlib import Path

from compiler import PERIOD, WINDOWS, Plan, decode, library
from experiments.phases.schedule import swims
from life import Engine, bounds, digest, read_mc, require, write_mc
from loop import LAP, Loop, move
from research.opening import ORIGINAL, PUSHES
from salvo import TARGET

HERE = Path(__file__).resolve().parent
CREDITS = (
    "Linear propagator in B3/S23, based on lumi's May 8, 2026 pattern and "
    "Ryan Russell's construction recipes.",
    "https://conwaylife.com/forums/viewtopic.php?p=228460#p228460",
    "https://github.com/RussellSprouts/shorter-snarkmaker-search",
)
ELBOW = {(-6244, 6831), (-6243, 6831), (-6244, 6832), (-6243, 6832)}


def construction(steps, recipes):
    """Pulse times of one window and the number of gun intervals it uses."""
    times, used = [], 0
    for index, lane, phase, ready, start in steps:
        recipe = recipes[str(index)]
        if start < ready:
            intervals, offsets = swims(ready % 8, ready - start, 0)
            times += [ready + t + used * PERIOD for t in offsets]
            used += intervals
        t = start + used * PERIOD
        times.append(t)
        for gap in recipe["gaps"]:
            t += gap
            times.append(t)
        used += recipe["cost"]
    return times, used


def compile_route(loop, route, recipes):
    """Opening, two construction windows and tail, without the closing trim."""
    gaps = [g for d in route["opening"] for g in PUSHES[d]]
    start = len(ORIGINAL)
    saved = (sum(ORIGINAL) - sum(gaps)) // 8 * 8
    times = list(accumulate(gaps, initial=0))[:-1]
    book = library()
    for (begin, end), steps in zip(WINDOWS, route["windows"]):
        old = sum(r.consumed for _, r in decode(loop.times, book, begin, end))
        window, used = construction(steps, recipes)
        times += [t - saved for t in loop.times[start:begin] + window]
        saved += PERIOD * (old - used)
        start = end
    base = loop.times[start] - saved
    times += [base + t for t in route["tail"]]
    shortened = loop.times[-1] - times[-1]
    require(shortened % 8 == 0, "Loop closure")
    return Plan(times, shortened // 8 + route["closing"], [])


def assemble(loop, plan, elapsed):
    """Loop.assemble, but seen `elapsed` ticks into the lap.

    The gap that closes the loop is also allowed to shrink here: only the
    90-tick reader limit constrains it.
    """
    times, trim = plan.times, plan.trim
    period = LAP - 8 * trim
    require(all(b - a >= 90 for a, b in zip(times, times[1:] + [period])),
            "Gliders are too close")
    far = move(loop.reflector, trim, -trim)
    near = set(loop.reader)

    def returning(time):
        k, phase = divmod(loop.times[-1] - time - 8 * trim + elapsed, 4)
        return move(loop.sw[phase], -k, k)

    for t in times:
        relative = t + 4 * trim - elapsed
        if relative < 168000:
            k, phase = divmod(elapsed - t, 4)
            near.update(move(loop.ne[phase], k, -k))
        elif relative > 174000:
            near.update(returning(t))
        else:
            far.update(returning(t + 4096))
    return near | loop.engine.run(far, 4096)


def build(engine, route, recipes):
    loop = Loop.load(engine)
    plan = compile_route(loop, route, recipes)
    seed = assemble(loop, plan, route["elapsed"])
    require(ELBOW <= seed, "Unexpected elbow")
    seed = (seed - ELBOW) | move(ELBOW, route["elbow"], route["elbow"])
    if route["settle"]:
        seed = engine.run(seed, route["settle"])
    return plan, seed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--route", type=Path, default=HERE / "route.json")
    parser.add_argument("--output", type=Path,
                        help="write the pattern here instead of comparing it")
    parser.add_argument("--verify", action="store_true",
                        help="also simulate the copies (about a minute)")
    parser.add_argument("--cycles", type=int, default=3)
    args = parser.parse_args()
    data = json.loads(args.route.read_text())
    engine = Engine()
    plan, seed = build(engine, data["route"], data["recipes"])
    width, height = bounds(seed)
    name = f"w{width}-p{len(seed)}-{digest(seed)[:8]}"
    print(f"Rebuilt {name}: {width} x {height}, {len(seed)} cells, "
          f"{plan.cycle} generations per copy, {len(plan.times)} pulses")
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
        path = args.output / f"{name}.mc"
        write_mc(path, seed, [*CREDITS, f"{width} x {height}, {len(seed)} starting "
                              f"cells, {plan.cycle} ticks per copy."])
        print("Saved to", path)
    else:
        require(name == data["name"], f"Expected {data['name']}")
        require(seed == read_mc(HERE / f"{name}.mc"), "Differs from the saved file")
        print("Identical to the saved file")
    if args.verify:
        from experiments.doubles.check import check
        report = check(engine, seed, plan.trim, args.cycles)
        if args.output:
            path.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
        print(report["status"], report.get("reason", ""), f"({args.cycles} copies)")


if __name__ == "__main__":
    main()
