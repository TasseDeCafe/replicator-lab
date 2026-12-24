"""Check the saved loops again, each at the strictest level it passes.

exact      The repository's verify() with its original one-lap landmarks.
moved      The same, after moving two landmarks: the child's elbow block sits
           further along its diagonal, and the closing signal arrives earlier.
described  Some slow gliders are still flying to the far end after one lap, so
           no list of finished landmarks applies. The parent has to recur, and
           whatever else is present is only counted.

Every full copy is compared cell for cell by the unmodified verify() at all
three levels.
"""
import argparse
import json
from pathlib import Path

from compiler import Plan
from life import Engine, bounds, components, digest, read_mc, require
from loop import Loop
from verify import Mismatch, reference, verify

HERE = Path(__file__).resolve().parent
ELBOW = {(-6244, 6999), (-6243, 6999), (-6244, 7000), (-6243, 7000)}


def southwest(engine, cells):
    """The gliders of a pattern that travel southwest."""
    return [c for c in components(cells) if len(c) == 5 and
            engine.run(set(c), 4) == {(x-1, y+1) for x, y in c}]


def landmarks(engine, elbow=0, closing=0, elapsed=0):
    """The May 8 one-lap landmarks. With all zeros they are unchanged.

    elbow: cells the elbow block moved southeast. closing: ticks by which the
    closing signal is early. elapsed: age of the saved state within the lap.
    """
    parts = reference(Loop.load(engine))
    if elbow:
        require(ELBOW <= parts, "Unexpected elbow")
        parts = (parts - ELBOW) | {(x+elbow, y+elbow) for x, y in ELBOW}
    if closing or elapsed:
        signal, = southwest(engine, parts)
        require(closing % 4 == elapsed % 4 == 0, "The signal would change phase")
        back = (closing - elapsed) // 4
        parts = (parts - set(signal)) | {(x+back, y-back) for x, y in signal}
    return parts


def check(engine, seed, trim, cycles=3, parts=None):
    """Compare with the given landmarks, or describe the one-lap state."""
    plan = Plan([], trim, [])
    width, height = bounds(seed)
    result = dict(width=width, height=height, population=len(seed),
                  generations=plan.cycle, seed_sha256=digest(seed), trim=trim)
    if parts is None:
        lap = engine.run(seed, plan.lap)
        if not seed <= lap:
            return dict(result, status="rejected",
                        reason="The seed does not recur after one lap")
        extra = lap - seed
        flying = len(southwest(engine, extra))
        result.update(gliders_at_one_lap=flying,
                      other_new_cells_at_one_lap=len(extra) - 5*flying)
        # verify() shifts far-end landmarks by the trim, so undo that here.
        parts = {(x, y) if x >= -30000 else (x-trim, y+trim) for x, y in extra}
    try:
        result.update(verify(engine, seed, plan, parts, cycles))
    except Mismatch as error:
        return dict(result, status="rejected", reason=str(error))
    return dict(result, status="verified")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", help="saved loops; default: all")
    parser.add_argument("--cycles", type=int, default=3)
    parser.add_argument("--write", action="store_true", help="update the reports")
    args = parser.parse_args()
    engine = Engine()
    failed = 0
    for name in args.names or sorted(p.stem for p in HERE.glob("w*.mc")):
        path = HERE / f"{name}.json"
        old = json.loads(path.read_text())
        moved = old.get("moved", {})
        level = old["level"]
        parts = None if level == "described" else landmarks(engine, **moved)
        report = check(engine, read_mc(path.with_suffix(".mc")), old["trim"],
                       args.cycles, parts)
        report = dict(level=level, **({"moved": moved} if moved else {}), **report)
        failed += report["status"] != "verified"
        print(name, level, report["status"], report.get("reason", ""), flush=True)
        if args.write and report["status"] == "verified":
            path.write_text(json.dumps(report, indent=2) + "\n")
    raise SystemExit(bool(failed))


if __name__ == "__main__":
    main()
