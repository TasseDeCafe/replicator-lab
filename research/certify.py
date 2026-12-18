"""Trusted worker. Accept only a seed and geometry, never agent code or verdicts."""
import json
from pathlib import Path
import sys

# Launched with -I in a fresh interpreter, independent of generator state.
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compiler import Plan
from life import Engine, bounds, digest, read_mc
from loop import Loop
from verify import Mismatch, reference, verify

DEPTH = 3
FAMILY = "may8"


def certify(path, family, trim, memory, timeout):
    if family != FAMILY:
        return dict(status="unsupported", reason="No reviewed verifier for this architecture")
    engine = Engine(memory, timeout)
    loop = Loop.load(engine)
    seed = read_mc(path)
    plan = Plan([], trim, [])
    width, height = bounds(seed)
    result = dict(width=width, height=height, population=len(seed), generations=plan.cycle,
                  seed_sha256=digest(seed), engine=engine.version)
    try:
        result.update(verify(engine, seed, plan, reference(loop), DEPTH))
    except Mismatch as error:
        return dict(result, status="rejected", reason=str(error))
    return dict(result, status="verified")


if __name__ == "__main__":
    import subprocess
    try:
        result = certify(**json.load(sys.stdin))
    except subprocess.TimeoutExpired as error:
        result = dict(status="timeout", reason=str(error))
    print(json.dumps(result))
