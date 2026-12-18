"""Cross-check the phase states, the swim planner and the independently checked seeds."""
from collections import Counter
import json
import unittest

from compiler import MIN_GAP, PERIOD, WINDOWS, library
from compiler import decode as tape_decode
from experiments.pairs.catalog import confirm, impact
from experiments.phases.schedule import SWIMS, decode, flipped, other, outputs, swims
from experiments.phases.search import CATALOG, Reader, explore, floor_width, schedule, signature
from life import Engine, bounds, digest, read_mc
from loop import DATA, Loop, move
from research.opening import BLOCK, stream


class SwimTests(unittest.TestCase):
    def test_cheapest_swims(self):
        for residue in range(8):
            for miss in range(1, 400):
                for weight in (0, 150):
                    spent, offsets = swims(residue, miss, weight)
                    free = removed = 0
                    for start in offsets:
                        self.assertGreaterEqual(start, free)
                        removed += next(n for residues, n in SWIMS if (residue+start) % 8 in residues)
                        free = start + MIN_GAP
                    self.assertEqual(removed, spent)
                    self.assertLessEqual(free, PERIOD*spent - miss)
        # One double swim covers a recipe due 100 ticks ago. The earlier
        # scheduler charged two of them, or four gun intervals.
        self.assertEqual(swims(0, 100, 0), (2, (7,)))
        # A recipe that is slightly late costs a single gun glider.
        self.assertEqual(swims(5, 20, 0), (1, (0,)))
        self.assertEqual(swims(5, 40, 0)[0], 2)

    def test_single_swims_decode(self):
        book = library()
        times = [5, 97, 199, 400]
        ops = decode(times, book, 0, 3)
        self.assertEqual([(r.kind, r.consumed) for _, r in ops],
                         [("swim", 1), ("swim", 1), ("swim", 2)])
        with self.assertRaisesRegex(ValueError, "unknown"):
            tape_decode(times, book, 0, 3)
        self.assertEqual(other(("NE black odd", 3)), ("NE black even", 3))


class PhaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = Engine()
        cls.loop = Loop.load(cls.engine)
        cls.book = library()
        cls.windows = [outputs(cls.loop.times, cls.book, w) for w in WINDOWS]
        cls.graph, cls.trace, cls.evidence = explore(cls.engine, cls.windows)

    def test_phase_states(self):
        self.assertEqual([s["most_states"] for s in self.evidence], [2, 16, 8])
        self.assertEqual([s["states"] for s in self.evidence], [29, 757, 527])
        self.assertEqual([s["arrivals"] for s in self.evidence], [80, 1402, 1090])
        # The whole construction one tick later is reachable at every step.
        # It coincides with the tape wherever the settled state is a still life.
        twins = flipped(self.graph)
        self.assertTrue(all(t is not None for row in twins for t in row))
        self.assertEqual([row.count(0) for row in twins], [17, 69, 129])
        # Replay arrivals that start from a shifted state with one Golly run
        # each, independently of the tiled batches.
        checked = 0
        for section, (steps, _) in zip(self.graph, self.trace):
            for k in range(0, len(steps), 23):
                for a, targets in section["edges"][k].items():
                    if a == 0:
                        continue
                    before = set(section["levels"][k][a])
                    self.assertNotEqual(before, steps[k][0])
                    self.assertEqual(signature(before), signature(steps[k][0]))
                    for b, arrivals in targets.items():
                        kind, shift = arrivals[0]
                        after = impact(self.engine, before, steps[k][2]+shift, kind.endswith("even"))
                        self.assertEqual(after, set(section["levels"][k+1][b]))
                        checked += 1
        self.assertGreater(checked, 20)

    def test_reader_needs_ninety_ticks(self):
        # Recipe tables for closer gliders would need a different reader.
        x, y = min(self.loop.ne[0])
        reader = {pt for pt in move(self.loop.reader, -x, -y) if pt[0] < 400}

        def run(times, ticks):
            return self.engine.run(reader | (stream(times) - BLOCK), ticks)

        one = run([0], 4000)
        self.assertEqual(one & reader, reader)
        self.assertEqual(len(one - reader), 10)
        passed = [gap for gap in range(40, 100)
                  if run([0, gap], 4000) == one | (run([0], 4000-gap) - reader)]
        self.assertEqual(passed, list(range(90, 100)))

    def test_schedule_and_verified_seeds(self):
        pairs = confirm(self.engine, self.trace, json.loads(CATALOG.read_text()))
        reader = Reader(self.loop, self.book, self.windows, self.graph)
        for model, width in [("tape", 36717), ("flipped", 35937)]:
            plan, _ = schedule(self.loop, reader, self.graph, pairs, 0, model)
            self.assertEqual(bounds(self.loop.original)[0]-plan.trim, width)
        # The arrival that fails in the reader is excluded by kind and lane,
        # so it cannot return under the label of the shifted phase.
        repairs = [dict(output=18, category="NE white even", shift=1),
                   dict(output=19, pair=(160160, ("NE white even", 1), ("NE white even", 0)))]
        for weight, expected, excluded in [
            (0, ((35772, 35702), 11237, 571145, "3271aec1"), repairs),
            (250, ((39312, 39242), 10041, 627785, "9639ed69"), []),
        ]:
            plan, removed = schedule(self.loop, reader, self.graph, pairs, weight)
            self.assertEqual(removed, excluded)
            seed = self.loop.assemble(plan.times, plan.trim)
            self.assertEqual((bounds(seed), len(seed), plan.cycle, digest(seed)[:8]), expected)
            name = f"w{bounds(seed)[0]}-p{len(seed)}-{digest(seed)[:8]}"
            report = json.loads((DATA.parent / "results" / f"{name}.json").read_text())
            self.assertEqual(report["phases"], self.evidence)
            self.assertEqual(report["seed_sha256"], digest(seed))
            self.assertEqual(read_mc(DATA.parent / "results" / f"{name}.mc"), seed)
            self.assertEqual(len(report["checkpoints"]), 3)
            if weight:
                continue
            self.assertEqual(floor_width(self.loop, plan, self.graph, self.book), (33477, 1797, 1644))
            self.assertEqual([edit["shifted"] for edit in plan.changes[1:]], [116, 114])
            self.assertEqual([len(edit["pairs"]) for edit in plan.changes[1:]], [3, 10])
            # The far-end window of the verified seed uses a one-glider swim.
            begin = 140 - plan.changes[0]["removed"] + WINDOWS[0][0] - 140
            count = WINDOWS[0][1] - WINDOWS[0][0] - plan.changes[1]["removed"]
            far = decode(plan.times, self.book, begin, begin+count)
            self.assertEqual(Counter(r.consumed for _, r in far if r.kind == "swim"), {1: 1})
            self.assertEqual(Counter(r.consumed for _, r in far if r.kind != "swim"),
                             {3: 185, 4: 70, 5: 1})
