"""Finite reproduction checks for the May 8 family, in unmodified B3/S23."""
from life import digest
from loop import DELAY, DY, LAP, move


class Mismatch(Exception):
    """The candidate failed, as distinct from the simulator failing."""


def compare(label, observed, expected):
    if observed != expected:
        raise Mismatch(f"{label}: {len(expected-observed)} missing, "
                       f"{len(observed-expected)} extra cells")


def reference(loop):
    """At one lap the parent recurs and its child circuitry has been placed."""
    state = loop.engine.run(loop.original, LAP)
    if not loop.original <= state or len(state - loop.original) != 338:
        raise RuntimeError("The reference did not match the May 8 one-lap state")
    return state - loop.original


def verify(engine, seed, plan, landmarks, cycles=3):
    """Compare every cell, including the parent after the child blocks its output.

    The expected oldest parent comes from a short run of a correctly aligned
    parent-child pair. It cannot be predicted by running a solitary unblocked
    parent indefinitely. The rest must match the preceding generation of
    replicators translated 168 rows, including all moving signals.
    """
    if not 1 <= cycles <= 10:
        raise ValueError("This verifier supports 1 to 10 successive copies")
    d = plan.trim
    parts = {(x+d, y-d) if x < -30000 else (x, y) for x, y in landmarks}
    halfway = engine.run(seed, plan.lap)
    compare("first lap", halfway, seed | parts)
    pair = engine.run(seed, DELAY) | move(seed, 0, DY)
    previous = seed
    checks = []
    for i in range(1, cycles+1):
        if i == 1:
            expected = pair
        else:
            delay = (i-1)*DELAY
            control = engine.run(pair, delay)
            younger = move(engine.run(seed, delay), 0, DY)
            if not younger <= control:
                raise Mismatch(f"Control interaction outside verified model at copy {i}")
            expected = (control - younger) | move(previous, 0, DY)

        current = engine.run(previous, plan.cycle)
        compare(f"copy {i}", current, expected)
        if not move(seed, 0, i*DY) <= current:
            raise Mismatch(f"Missing translated seed at copy {i}")
        checks.append(dict(copy=i, generation=i*plan.cycle,
                           population=len(current), state_sha256=digest(current)))
        previous = current
    return dict(lap_sha256=digest(halfway), checkpoints=checks)
