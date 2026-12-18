"""May 8 opening experiments. Times are absolute pulse times, without a final wait."""
from collections import Counter
from functools import cached_property, lru_cache
from itertools import accumulate

from compiler import (MIN_GAP, PERIOD, PUSHES, WINDOWS, Plan, best_push, compile_loop,
                      decode, library)
from life import bounds
from loop import LAP, move, phases
from verify import Mismatch, compare

ORIGINAL = PUSHES[44] * 7
PUSHES_308 = best_push(308)
GAPS = [gap for push in PUSHES_308 for gap in PUSHES[push]]
OPENING = list(accumulate(GAPS, initial=0))[:-1]
OLD_SAVING = (sum(ORIGINAL) - sum(GAPS)) // PERIOD * PERIOD
NEXT = sum(ORIGINAL) - OLD_SAVING
BLOCK = {(40, -43), (41, -43), (40, -42), (41, -42)}
NE = phases({(0, 0), (1, 0), (2, 0), (2, 1), (1, 2)}, 1)
CONTEXT = WINDOWS[0][0] - len(ORIGINAL)


def limits(times, original_width, target, saved=OLD_SAVING, book=None):
    """Optimistic bounds conditional on a given opening and the current output model."""
    book = library() if book is None else book
    ops = [r for window in WINDOWS for _, r in decode(times, book, *window)]
    counts = Counter(r.kind for r in ops if r.kind != "swim")
    minima = {kind: min(r.consumed for r in book[kind]) for kind in counts}
    intervals = sum(r.consumed for r in ops)
    cost = PERIOD // 8
    fixed = original_width - saved // 8 - cost * intervals
    floor = sum(n * minima[k] for k, n in counts.items())
    capacity = (target - fixed) // cost
    outputs = sum(counts.values())
    return dict(intervals=intervals, interval_width=cost, fixed=fixed, counts=counts,
                minima=minima, outputs=outputs, optimistic_width=fixed + floor * cost,
                all_three_width=fixed + outputs * 3 * cost, target=target,
                available_intervals=capacity, max_three_outputs=capacity // 3)


def stream(times):
    cells = BLOCK.copy()
    for stamp in times:
        k, phase = divmod(-stamp, 4)
        cells.update(move(NE[phase], k, -k))
    return cells


def evolve(engine, pulses, ticks):
    try:
        return engine.run(stream(pulses), ticks)
    except ValueError as error:
        # bgolly emits an M2 header with no root on extinction.
        if str(error) != "Empty pattern":
            raise
        return set()


def component(engine, pulses, evidence=None):
    observed = evolve(engine, pulses, 17000)
    expected = move(BLOCK, 154, -154)
    if evidence is not None:
        extra = observed - expected
        evidence.update(missing=len(expected-observed), extra=len(extra))
        if len(extra) <= 16:
            evidence["residue"] = [list(pt) for pt in sorted(extra)]
    compare("opening", observed, expected)


class OpeningLab:
    def __init__(self, loop, target):
        self.loop = loop
        self.engine = loop.engine
        self.width = bounds(loop.original)[0]
        self.limits = limits(loop.times, self.width, target)
        self.base = lru_cache(maxsize=3)(lambda w: compile_loop(loop.times, w))

    def plan(self, candidate):
        pulses, gain = candidate["pulses"], candidate["gain"]
        if not pulses or pulses[0] != 0 or gain % PERIOD:
            raise Mismatch("closure: initial pulse or gun phase")
        base = self.base(candidate["weight"])
        trim = base.trim + gain // 8
        times = pulses + [t - gain for t in base.times[len(OPENING):]]
        if not (0 <= trim <= 35000 and self.loop.times[-1] - times[-1] == trim * 8):
            raise Mismatch("closure: return time")
        if any(b - a < MIN_GAP for a, b in zip(times, times[1:] + [LAP - 8 * trim])):
            raise Mismatch("spacing: less than minimum separation")
        return Plan(times, trim, base.changes)

    def neighbor_state(self, pulses, neighbors, arrival):
        # End in the same frame immediately before the first recompiled window.
        # Include the entire intervening construction, even escaped gliders and debris.
        elapsed = self.loop.times[WINDOWS[0][0]] - sum(ORIGINAL)
        return evolve(self.engine, pulses + neighbors, arrival + elapsed)

    @cached_property
    def control(self):
        times = self.loop.times
        return self.neighbor_state(times[:len(ORIGINAL)], times[len(ORIGINAL):WINDOWS[0][0]],
                                   sum(ORIGINAL))

    def context(self, candidate, plan):
        pulses = candidate["pulses"]
        neighbors = plan.times[len(pulses):len(pulses) + CONTEXT]
        arrival = NEXT - candidate["gain"]
        observed = self.neighbor_state(pulses, neighbors, arrival)
        compare("neighboring construction", observed, self.control)
        expected = [t - OLD_SAVING - candidate["gain"]
                    for t in self.loop.times[len(ORIGINAL):WINDOWS[0][0]]]
        if neighbors != expected:
            raise Mismatch("neighboring construction: wrong arrival times")
