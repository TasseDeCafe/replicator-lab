"""Search and validate smaller versions of lumi's May 8 linear propagator."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import tempfile
import time

from compiler import compile_loop, WINDOWS
from life import bounds, digest, Engine, read_mc, require, write_mc
from loop import DATA, Loop
from verify import Mismatch, reference, verify

ROOT = DATA.parent
RESULTS = ROOT / "results"


def write_atomic(path, text):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
        f.write(text)
    Path(f.name).replace(path)


def key(engine):
    h = hashlib.sha256()
    for file in ("life.py", "compiler.py", "loop.py", "verify.py", "lab.py",
                 "data/may8.mc", "data/sc90b5p120-gliders.txt"):
        h.update((ROOT / file).read_bytes())
    h.update(Path(engine.binary).read_bytes())
    return h.hexdigest()


def generate(loop, weights, mode):
    first = compile_loop(loop.times, 0, ())
    compare = read_mc(DATA / "shorter-loop.mc")
    require(loop.assemble(first.times, first.trim) == compare, "Shorter loop regression")
    unique = {}
    for w in weights:
        windows = {"both": WINDOWS, "first": WINDOWS[:1], "second": WINDOWS[1:],
                   "push": ()}[mode]
        plan = compile_loop(loop.times, w, windows)
        code = tuple(plan.times)
        if code in unique:
            unique[code][0].append(w)
            continue
        seed = loop.assemble(plan.times, plan.trim)
        unique[code] = ([w], plan, seed)
    return list(unique.values())


def record(item, context, args):
    weights, plan, seed = item
    engine, marks, revision = context
    identifier = digest(seed)
    width, height = bounds(seed)
    name = f"w{width}-p{len(seed)}-{identifier[:8]}"
    result = dict(name=name, weights=weights, mode=args.mode, width=width,
                  height=height, population=len(seed), generations=plan.cycle,
                  pulses=len(plan.times), edits=plan.changes, trim=plan.trim,
                  seed_sha256=identifier, revision=revision, engine=engine.version)
    report = RESULTS / (name + ".json")
    file = RESULTS / (name + ".mc")
    if report.exists() and not args.fresh:
        last = json.loads(report.read_text())
        if (last.get("revision") == revision and last.get("seed_sha256") == identifier
                and last.get("status") == "passed" and len(last["checkpoints"]) >= args.cycles
                and file.exists() and read_mc(file) == seed):
            print(f"Cached {name}, {len(last['checkpoints'])} copies checked", flush=True)
            return last

    start = time.monotonic()
    print(f"Testing {name}  {plan.cycle:,} generations per copy", flush=True)
    try:
        result.update(verify(engine, seed, plan, marks, args.cycles))
    except Mismatch as error:
        result.update(status="rejected", reason=str(error))
        # Never replace a previously successful file with a failed test.
        report = RESULTS / (name + f"-failed-{revision[:8]}.json")
    else:
        result.update(status="passed")
        with tempfile.TemporaryDirectory(dir=RESULTS) as d:
            staging = Path(d) / name
            write_mc(staging, seed, [
                "Experimental linear propagator in Conway's Life.",
                "Based on lumi's May 8, 2026 pattern and Ryan Russell's construction recipes.",
                "https://conwaylife.com/forums/viewtopic.php?p=228460#p228460",
                "https://github.com/RussellSprouts/shorter-snarkmaker-search",
                f"{width} x {height}, {len(seed)} starting cells, lap {plan.lap}.",
                f"Each new copy matches the seed {plan.cycle} ticks later, 168 rows down.",
                f"Tested for {args.cycles} copies. This is a finite test.",
                "In Golly zoom into the upper right, near (-6400,6781).",
            ])
            staging.replace(file)
    result["seconds"] = round(time.monotonic()-start, 3)
    write_atomic(report, json.dumps(result, indent=2) + "\n")
    print(f"{result['status'].upper()} {name} {result.get('reason', '')}", flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "search"])
    parser.add_argument("--weights", type=int, nargs="+", default=[0, 60, 150],
                        help="additional cost in ticks per recipe glider")
    parser.add_argument("--mode", choices=["both", "first", "second", "push"], default="both")
    parser.add_argument("--cycles", type=int, choices=range(1, 11), default=3)
    parser.add_argument("--workers", type=int, choices=[1, 2], default=1)
    parser.add_argument("--fresh", action="store_true", help="ignore previous validation")
    args = parser.parse_args()
    if any(w < 0 for w in args.weights):
        parser.error("Weights must be nonnegative")
    engine = Engine()
    loop = Loop.load(engine)
    items = generate(loop, args.weights, args.mode)
    print(f"Reconstructed both baselines. {len(loop.times)} pulses, {len(items)} distinct candidates.")
    for weights, plan, seed in items:
        print(f"weights {weights}   {bounds(seed)}   {len(seed):,} cells   {plan.cycle:,} ticks")
    if args.action == "plan":
        return
    RESULTS.mkdir(exist_ok=True)
    context = engine, reference(loop), key(engine)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(lambda item: record(item, context, args), items))
    passed = [r for r in results if r["status"] == "passed"]
    if not passed:
        raise SystemExit("No candidate passed the requested tests.")
    for field in ("width", "population"):
        print(f"Minimum {field} this run: {min(passed, key=lambda r:r[field])['name']}.mc")


if __name__ == "__main__":
    main()
