"""Cross-check catalog generation and scheduling of coupled glider arrivals."""
from collections import Counter
import json
import shutil
import unittest

from compiler import WINDOWS, compile_loop, library
from experiments.pairs.catalog import confirm, format_catalog, reference, scan
from life import Engine, bounds, digest, read_mc
from loop import DATA, Loop, move
from salvo import discover, near_context, optimistic_width, outputs, schedule


class PairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = Engine()
        cls.loop = Loop.load(cls.engine)
        cls.book = library()
        cls.windows = [outputs(cls.loop.times, cls.book, w) for w in WINDOWS]
        cls.trace = reference(cls.engine, cls.windows)
        cls.catalog = json.loads((DATA.parent / "experiments/pairs/r12.json").read_text())

    def test_bad_catalog(self):
        with self.assertRaisesRegex(ValueError, "does not match"):
            confirm(self.engine, self.trace, dict(self.catalog, radius=24))
        for row, reason in [
            ([2, 231, 234, 97, 1, 100, 0], "Invalid pair result"),
            ([2, 231, 232, 97, 1, 97, 0], "Bad pair span"),
        ]:
            with self.assertRaisesRegex(ValueError, reason):
                confirm(self.engine, self.trace, dict(self.catalog, matches=[row]))

    @unittest.skipUnless(shutil.which("c++"), "Catalog regeneration requires C++17")
    def test_native_filter(self):
        # Native generation must recover both three-step shortcuts. Compare
        # only these spans, since the second-lane set depends on neighbors.
        steps, _ = self.trace[2]
        starts = [231, 274]
        sample = [(steps[i:i+3], steps[i+3][0]) for i in starts]
        subset = scan(sample, 12)
        self.assertEqual(json.loads(format_catalog(subset)), subset)
        confirm(self.engine, sample, subset)
        # Move the first glider's left edge onto a word boundary. Translation
        # along its lane should preserve every hit, including its parity.
        shifted = []
        for ops, final in sample:
            dx = -(max(x for x, _ in ops[0][0]) + 45) % 64
            shifted.append(([(move(s, dx, -dx), op, lane) for s, op, lane in ops],
                            move(final, dx, -dx)))
        translated = scan(shifted, 12)
        self.assertEqual(sorted(translated["matches"]), sorted(subset["matches"]))
        self.assertEqual(translated["counts"], subset["counts"])
        regenerated = [[2, starts[s], starts[s]+3, *moves]
                       for s, i, j, *moves in subset["matches"] if j-i == 3]
        self.assertEqual(regenerated, [row for row in self.catalog["matches"] if row[2]-row[1] == 3])
        self.assertEqual(len(regenerated), 6)

    def test_catalog_transitions(self):
        routes = confirm(self.engine, self.trace, self.catalog)
        self.assertEqual(sum(map(len, routes.values())), 368)
        self.assertEqual(Counter(row[2]-row[1] for row in self.catalog["matches"]), {2: 362, 3: 6})
        # The two shortcuts are compatible with one another and the old
        # single-arrival substitutions. The edited path skips two emissions.
        arrivals, _ = discover(self.engine, self.windows)
        self.assertEqual(optimistic_width(self.loop, self.book, self.windows, arrivals, routes), 34522)
        fixed = dict(arrivals)
        t = self.windows[1][18].stamp
        fixed[t] = [item for item in fixed[t] if item != ("NE white even", 1)]
        index = {op.stamp: i for window in self.windows for i, op in enumerate(window)}
        for span, width in [(2, 36847), (3, 36922)]:
            selected = {t: [m for m in choices if index[m[0]]-index[t]+1 == span]
                        for t, choices in routes.items()}
            plan = compile_loop(self.loop.times, 0, arrivals=fixed, pairs=selected)
            self.assertEqual(bounds(self.loop.original)[0]-plan.trim, width)
        plan, excluded = schedule(self.loop, self.book, self.windows, near_context(self.loop),
                                  arrivals, 0, pairs=routes)
        self.assertEqual(excluded, [dict(output=18, category="NE white even", shift=1)])
        links = [(index[a], index[b]) for edit in plan.changes for a, b in edit.get("pairs", ())]
        self.assertEqual(len(links), 22)
        self.assertEqual([(i, j) for i, j in links if j-i > 1], [(231, 233), (274, 276)])
        seed = self.loop.assemble(plan.times, plan.trim)
        self.assertEqual((bounds(seed), len(seed), plan.cycle), ((36742, 36672), 11466, 586665))
        self.assertEqual(digest(seed)[:8], "633ffe05")
        self.assertEqual(seed, read_mc(DATA.parent / "results/w36742-p11466-633ffe05.mc"))
