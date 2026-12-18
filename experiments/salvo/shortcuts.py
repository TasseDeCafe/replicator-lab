"""Look for a single arrival that skips at least one construction step."""
from collections import defaultdict

from compiler import WINDOWS, library
from life import Engine, digest
from loop import Loop
from salvo import SECTIONS, TARGET, outputs, reactions


def shortcuts(engine, ops, entry):
    # Index every possible result of one arrival from each earlier state.
    # An exact match to a later reference could bypass intermediate steps.
    seen = defaultdict(list)
    state = TARGET
    for i, op in enumerate(ops):
        trials = reactions(engine, state, entry + ops[0].frame - op.frame, op.kind)
        state = trials[0, 0]
        for source in seen[digest(state)]:
            yield source, i
        for change, cells in trials.items():
            seen[digest(cells)].append((i, change))


def main():
    engine = Engine()
    loop = Loop.load(engine)
    book = library()
    for window, begin, end, entry in SECTIONS:
        ops = outputs(loop.times, book, WINDOWS[window])[begin:end]
        matches = list(shortcuts(engine, ops, entry))
        print(f"Window {window}, outputs {begin}..{end-1}, zero-based within section: {matches}")


if __name__ == "__main__":
    main()
