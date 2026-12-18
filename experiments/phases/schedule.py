"""Schedule arrivals over construction states that differ from the tape in oscillator phase.

A slow salvo that starts from a still life builds the same thing one tick
later, with every odd arrival swapped for an even one. The same holds for each
independent group of oscillators. The states and the arrivals that connect
them come from simulation. See README.md in this directory.
"""
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from itertools import accumulate

from compiler import MIN_GAP, PERIOD, PUSHES, WINDOWS, Plan, Recipe, best_push, library
from compiler import decode as tape_decode
from life import require, tick
from salvo import Output

# No-output pulses from the Swim section of the recipe table, as
# (pulse times mod 8, gun gliders removed). The tape uses only the first.
SWIMS = (((7,), 2), ((5, 1), 1))
CLOSURE = 8  # The far end moves one cell for every eight ticks saved in a lap.
MODELS = ("tape", "flipped", "all")


@dataclass
class Route:
    delta: int  # difference from original number of gun intervals consumed
    pulses: list
    pairs: tuple = ()  # selected spans, inclusive original stamps
    trail: tuple = ()  # linked list of (stamp, state index after that output)

    def score(self, weight):
        return PERIOD * self.delta + weight * len(self.pulses), len(self.pulses)

    def states(self):
        found, node = {}, self.trail
        while node:
            node, (stamp, state) = node
            found[stamp] = state
        return found


@lru_cache(maxsize=None)
def swims(residue, miss, weight):
    """Cheapest no-output pulses that let a recipe due `miss` ticks ago fire.

    Offsets are relative to the first free tick, whose time mod 8 is `residue`.
    Returns (gun intervals spent, pulse offsets). A pulse needs 90 ticks before
    the next one. Waiting is always possible, so for each count of intervals
    and pulses only the earliest finish matters.
    """
    best = {(0, 0): (0, ())}
    todo = [(0, 0)]
    answer = None
    while todo:
        todo.sort()
        spent, count = todo.pop(0)
        free, used = best[spent, count]
        cost = (PERIOD * spent + weight * count, count)
        if answer and cost >= answer[0]:
            continue
        if free <= PERIOD * spent - miss:
            answer = (cost, spent, used)
            continue
        for residues, removed in SWIMS:
            start = min(free + (r - residue - free) % 8 for r in residues)
            key = (spent + removed, count + 1)
            if key not in best or start + MIN_GAP < best[key][0]:
                best[key] = (start + MIN_GAP, used + (start,))
                if key not in todo:
                    todo.append(key)
    return answer[1], answer[2]


def decode(times, book, begin, end):
    """Like the tape decoder, and also recognizes one-glider swims."""
    gaps = tuple(b - a for a, b in zip(times, times[1:]))
    regular = [r for choices in book.values() for r in choices]
    result = []
    i = begin
    while i < end:
        matches = [r for r in regular if r.gaps and
                   times[i] % 8 == (5 + r.phase) % 8 and
                   gaps[i:i + len(r.gaps)] == r.gaps and
                   gaps[i + len(r.gaps)] >= r.wait]
        for residues, removed in SWIMS:
            if not matches and times[i] % 8 in residues:
                matches = [Recipe("swim", (times[i] - 5) % 8, (), MIN_GAP, removed, 0)]
        require(len(matches) == 1, f"Ambiguous or unknown operation at pulse {i}")
        op = matches[0]
        result.append((times[i], op))
        i += len(op.gaps) + 1
    require(i == end, "Incomplete final instruction")
    return result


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


def other(arrival):
    """The same lane one tick later."""
    kind, shift = arrival
    direction, color, parity = kind.split()
    return f"{direction} {color} {'even' if parity == 'odd' else 'odd'}", shift


def _advance(frontier, stamp, original, arrivals, book, weight, state):
    """Emit one output from every retained path. `state` labels a realigned result."""
    recipes = [(r, shift) for kind, shift in arrivals for r in book[kind]]
    options = {}
    for ready, path in frontier.items():
        for new, shift in recipes:
            target = (stamp + new.phase - original.phase
                      + 4 * (original.offset - new.offset - shift))
            spent, offsets = (0, ()) if target >= ready else swims(
                ready % 8, ready - target, weight)
            change = new.consumed - original.consumed
            nxt = target + sum(new.gaps) + new.wait - PERIOD * change
            delta = path.delta + spent + change
            size = len(path.pulses) + len(offsets) + 1 + len(new.gaps)
            if nxt in options and (delta * PERIOD + weight * size, size) >= options[nxt].score(weight):
                continue
            emitted = [ready + offset + path.delta * PERIOD for offset in offsets]
            absolute = target + (path.delta + spent) * PERIOD
            emitted.extend(accumulate(new.gaps, initial=absolute))
            trail = path.trail if state is None else (path.trail, (stamp, state))
            options[nxt] = Route(delta, path.pulses + emitted, path.pairs, trail)
    return options


def _prune(options, weight):
    # Discard paths dominated in both readiness and weighted cost.
    frontier = {}
    best = (float("inf"), float("inf"))
    for nxt, option in sorted(options.items()):
        if option.score(weight) < best:
            frontier[nxt] = option
            best = option.score(weight)
    return frontier


def _remove(frontier, intervals):
    """Bypass original gun intervals without emitting any pulses."""
    return {ready + intervals * PERIOD: Route(p.delta - intervals, p.pulses, p.pairs, p.trail)
            for ready, p in frontier.items()}


def _merge(into, options, weight):
    for ready, path in options.items():
        if ready not in into or path.score(weight) < into[ready].score(weight):
            into[ready] = path


def flipped(graph):
    """Index of the tape's state one tick later at every level, where reachable."""
    result = []
    for section in graph:
        row = []
        for level in section["levels"]:
            twin = frozenset(tick(set(level[0])))
            row.append(level.index(twin) if twin in level else None)
        result.append(row)
    return result


def optimize(times, book, window, weight, graph, pairs, banned=None, banned_pairs=None,
             model="all"):
    """Dynamic programming over (construction state, next available tick).

    `graph` holds, for each section, the states before every step and the
    arrivals leading from one to the next. State 0 is always the tape's. A pair
    from the catalog applies to the tape's state or to all of it one tick
    later. `banned` lists arrivals by output stamp, kind and lane shift, since
    a failure at operating speed belongs to the glider and not to its label.
    """
    require(model in MODELS, "Unknown state model")
    banned, banned_pairs = banned or {}, banned_pairs or set()
    begin, end = window
    ops = tape_decode(times, book, begin, end)
    indices = {stamp: i for i, (stamp, _) in enumerate(ops)}
    where = {stamp: (number, k) for number, section in enumerate(graph)
             for k, stamp in enumerate(section["stamps"])}
    twin = flipped(graph)

    def allowed(number, level, state):
        return model == "all" or state == 0 or (model == "flipped" and state == twin[number][level])

    frontier = {0: {times[begin - 1] + MIN_GAP: Route(0, [])}}
    pending = defaultdict(lambda: defaultdict(dict))
    for i, (stamp, original) in enumerate(ops):
        if original.kind == "swim":
            frontier = {state: _remove(f, original.consumed) for state, f in frontier.items()}
            continue
        number, k = where[stamp]
        if k == 0:
            # The next construction starts from its own block.
            start = {}
            for f in frontier.values():
                _merge(start, f, weight)
            frontier = {0: start}
        new = defaultdict(dict)
        for a, f in frontier.items():
            for b, choices in graph[number]["edges"][k].get(a, {}).items():
                choices = [c for c in choices if c not in banned.get(stamp, ())]
                if choices and allowed(number, k + 1, b):
                    _merge(new[b], _advance(f, stamp, original, choices, book, weight, b), weight)
            for finish, first, second in pairs.get(stamp, ()):
                j = indices[finish]
                last = where[finish][1] + 1
                for source, result, view in ((0, 0, lambda c: c),
                                             (twin[number][k], twin[number][last], other)):
                    if a != source or result is None or not allowed(number, last, result):
                        continue
                    one, two = view(first), view(second)
                    if (stamp, finish, one, two) in banned_pairs:
                        continue
                    mid = _advance(f, stamp, original, [one], book, weight, None)
                    mid = _remove(mid, sum(r.consumed for _, r in ops[i+1:j]))
                    done = _advance(mid, finish, ops[j][1], [two], book, weight, result)
                    for path in done.values():
                        path.pairs += ((stamp, finish),)
                    _merge(pending[j][result], done, weight)
        for b, extra in pending.pop(i, {}).items():
            _merge(new[b], extra, weight)
        frontier = {b: _prune(f, weight) for b, f in new.items() if f}
        require(frontier, f"No arrival left for the output at {stamp}")
    valid = [p for f in frontier.values() for ready, p in f.items() if ready <= times[end]]
    require(valid, f"No feasible schedule for window {window}")
    return min(valid, key=lambda path: path.score(weight))


def compile_loop(times, weight, graph, pairs, banned=None, banned_pairs=None, model="all"):
    """Return the plan and the selected route through each window."""
    old = PUSHES[44] * 7
    require(list(accumulate(old, initial=0)) == times[:len(old)+1], "Unknown block move")
    pushes = best_push(7 * 44)
    new = [delay for depth in pushes for delay in PUSHES[depth]]
    pulses = list(accumulate(new, initial=0))[:-1]
    # No gun exists during the opening push, so its saving need not be a whole
    # gun period. Only the closure of the loop constrains it.
    saved = (sum(old) - sum(new)) // CLOSURE * CLOSURE
    edits = [dict(block_push=pushes, saved_ticks=saved, removed=len(old)-len(new))]
    cursor = len(old)
    book = library()
    routes = []
    for begin, end in WINDOWS:
        path = optimize(times, book, (begin, end), weight, graph, pairs, banned, banned_pairs, model)
        routes.append(path)
        pulses.extend(t - saved for t in times[cursor:begin] + path.pulses)
        saved -= path.delta * PERIOD
        edits.append(dict(window=(begin, end), saved_ticks=-path.delta * PERIOD,
                          removed=end-begin-len(path.pulses), pairs=path.pairs,
                          shifted=sum(1 for state in path.states().values() if state)))
        cursor = end
    pulses.extend(t - saved for t in times[cursor:])
    require(saved >= 0 and saved % CLOSURE == 0, "Infeasible loop duration")
    return Plan(pulses, saved // CLOSURE, edits), routes
