"""Run with python3 -m unittest -v. No network, GUI, or persistent outputs."""
import json
import re
from pathlib import Path
import tempfile
import unittest

from compiler import WINDOWS, best_push, compile_loop, decode, library
from life import Engine, bounds, digest, read_mc, tick, write_mc
from loop import DATA, DELAY, DY, Loop, move
from verify import Mismatch, compare, reference, verify


class LabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = Engine()
        cls.loop = Loop.load(cls.engine)

    def test_baselines(self):
        original = self.loop.original
        self.assertEqual(len(original), 12376)
        self.assertEqual(bounds(original), (43132, 43062))
        self.assertEqual(best_push(308), (50, 50, 50, 50, 50, 34, 24))
        plan = compile_loop(self.loop.times, 0, ())
        restored = self.loop.assemble(plan.times, plan.trim)
        self.assertEqual(restored, read_mc(DATA / 'shorter-loop.mc'))
        self.assertEqual(plan.cycle, 676905)

    def test_macrocells_and_golly(self):
        # Independent check of y-axis convention and time direction.
        a = {(-2, 1), (-1, 2), (-3, 3), (-2, 3), (-1, 3)}
        b = a
        for _ in range(4):
            b = tick(b)
        self.assertEqual(b, move(a, 1, 1))
        self.assertEqual(self.engine.run(a, 4), b)
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'test.mc'
            write_mc(path, a)
            with self.assertRaises(ValueError):
                read_mc(path, generation=4)
            path.write_text(path.read_text().replace('B3/S23', 'B36/S23'))
            with self.assertRaises(ValueError):
                read_mc(path)

    def test_timing_constraints(self):
        for window, count in zip(WINDOWS, [256, 292]):
            ops = decode(self.loop.times, library(), *window)
            self.assertEqual(sum(r.kind != 'swim' for _, r in ops), count)
        broken = list(self.loop.times)
        broken[1] = 89
        with self.assertRaisesRegex(ValueError, 'close'):
            self.loop.assemble(broken, 0)
        with self.assertRaisesRegex(ValueError, 'closure'):
            self.loop.assemble(self.loop.times, 1)

    def test_equal_counts_are_insufficient(self):
        with self.assertRaises(Mismatch):
            compare("position", {(0, 0)}, {(0, 1)})
        # Even with a correct offspring, a stray cell must fail the full test.
        plan = compile_loop(self.loop.times, 0)
        seed = {(0, 0)}
        child = move(seed, 0, DY)
        class BrokenEngine:
            def run(self, state, ticks):
                if ticks == plan.cycle:
                    return state | child | {(11, 12)}
                return state
        with self.assertRaisesRegex(Mismatch, '1 extra'):
            verify(BrokenEngine(), seed, plan, set(), 1)

    def test_one_tick_delay_breaks_construction(self):
        plan = compile_loop(self.loop.times, 0)
        good = self.loop.assemble(plan.times, plan.trim)
        altered = plan.times.copy()
        altered[1] += 1
        bad = self.loop.assemble(altered, plan.trim)
        self.assertEqual(len(bad), len(good))
        with self.assertRaisesRegex(Mismatch, 'first lap'):
            verify(self.engine, bad, plan, reference(self.loop), 1)

    def test_distinct_objectives(self):
        for weight, expected in [(0, (39952, 12211, 638025)), (150, (41362, 11731, 660585))]:
            plan = compile_loop(self.loop.times, weight)
            seed = self.loop.assemble(plan.times, plan.trim)
            self.assertEqual((bounds(seed)[0], len(seed), plan.cycle), expected)
            self.assertEqual(plan.cycle, 688905 - 16 * plan.trim)

    def test_replay_seeds(self):
        # The tours are self-contained so Golly needs access to only one file.
        for script, source in [
            ('May8.lua', 'data/may8.mc'),
            ('FullCycle.lua', 'results/w39952-p12211-1e5de2d3.mc'),
            ('FullCycle-36742.lua', 'results/w36742-p11466-633ffe05.mc'),
        ]:
            with self.subTest(script=script), tempfile.TemporaryDirectory() as root:
                text = (DATA.parent / 'replay' / script).read_text()
                match = re.search(r'\[(=*)\[(\[M2\].*?)\]\1\]', text, re.S)
                self.assertIsNotNone(match)
                embedded = Path(root) / 'seed.mc'
                embedded.write_text(match[2])
                self.assertEqual(read_mc(embedded), read_mc(DATA.parent / source))

    def test_saved_records(self):
        for path in (DATA.parent / 'results').glob('*.json'):
            result = json.loads(path.read_text())
            if result['status'] != 'passed':
                continue
            seed = read_mc(path.with_suffix('.mc'))
            self.assertEqual(digest(seed), result['seed_sha256'])
            self.assertEqual(len(seed), result['population'])
            self.assertEqual(bounds(seed), (result['width'], result['height']))
            for i, check in enumerate(result['checkpoints'], start=1):
                self.assertEqual(check['generation'], result['generations'] * i)
            # The parent is 729 generations past the starting phase.
            # Its population can differ from the newborn's.
            pair = self.engine.run(seed, DELAY) | move(seed, 0, DY)
            first = result['checkpoints'][0]
            self.assertEqual(first['population'], len(pair))
            self.assertEqual(first['state_sha256'], digest(pair))
