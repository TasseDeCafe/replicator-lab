"""Cross-check the salvo model against real flight and independently checked seeds."""
import json
import unittest

from compiler import WINDOWS, compile_loop, library
from life import Engine, bounds, components, digest, read_mc, tick
from loop import DATA, Loop, move
from salvo import (SETTLE, SW, TARGET, category, discover, near_context, optimistic_width,
                   outputs, reactions, schedule)


def sw_phase(cells):
    """Advance a southwest glider to the template, measuring phase independently."""
    for phase in range(4):
        x, y = min(cells)
        if move(cells, -x, -y) == SW:
            return x+y, phase
        cells = tick(cells)
    return None


class SalvoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = Engine()
        cls.loop = Loop.load(cls.engine)
        cls.book = library()
        cls.windows = [outputs(cls.loop.times, cls.book, w) for w in WINDOWS]

    def test_in_flight_salvo(self):
        # At this instant all 234 far-end outputs are clear of the transmitter
        # and none has reached the southwest target block.
        x, y = min(self.loop.ne[0])
        scene = move(self.engine.run(self.loop.original, 153000), -x, -y)
        groups = sorted((c for c in components(scene) if len(c) == 5
                         and min(c)[0] < 400 and sum(min(c)) > 90), key=min)
        signals = [v for c in groups if (v := sw_phase(c)) is not None]
        ops = self.windows[0][22:]
        self.assertEqual(len(signals), 234)
        self.assertEqual(len(signals), len(ops))
        for (lane, phase), op in zip(signals, ops):
            self.assertEqual(lane + op.frame, 6475)
            self.assertEqual(phase % 2, int(op.kind.endswith("even")))

    def test_isolated_tiles(self):
        result = reactions(self.engine, TARGET, 4, "NE white odd")
        self.assertEqual(len(result), 50)
        for shift, flip in ((-12, 0), (0, 0), (0, 1), (12, 1)):
            glider = move(tick(SW) if flip else SW, 46, 4-46+shift)
            isolated = self.engine.run(TARGET | glider, SETTLE)
            self.assertEqual(result[shift, flip], isolated)
        with self.assertRaisesRegex(ValueError, "isolation"):
            reactions(self.engine, move(TARGET, 240, 0), 4, "NE white odd")
        self.assertEqual(category("NE black odd", -3, 1), "NE white even")
        self.assertEqual(category("NE black odd", 2, 0), "NE black odd")

    def test_discovery_and_reader_repair(self):
        choices, evidence = discover(self.engine, self.windows)
        self.assertEqual([s["sites"] for s in evidence], [17, 104, 137])
        self.assertEqual(sum(s["alternatives"] for s in evidence), 602)
        self.assertEqual(optimistic_width(self.loop, self.book, self.windows, choices), 34732)
        self.assertEqual(optimistic_width(self.loop, self.book, self.windows, {}), 36232)
        # A locally equivalent output loses its equivalence at full speed.
        fast = compile_loop(self.loop.times, 0, arrivals=choices)
        self.assertEqual(bounds(self.loop.original)[0] - fast.trim, 36997)
        context = near_context(self.loop)
        for weight, width in [(0, 37012), (150, 39952)]:
            plan, removed = schedule(self.loop, self.book, self.windows, context, choices, weight)
            self.assertEqual(removed, [dict(output=18, category="NE white even", shift=1)]
                             if weight == 0 else [])
            seed = self.loop.assemble(plan.times, plan.trim)
            self.assertEqual(bounds(seed)[0], width)
            name = f"w{width}-p{len(seed)}-{digest(seed)[:8]}"
            report = json.loads((DATA.parent / "results" / f"{name}.json").read_text())
            self.assertEqual(report["salvos"], evidence)
            self.assertEqual(report["seed_sha256"], digest(seed))
            self.assertEqual(read_mc(DATA.parent / "results" / f"{name}.mc"), seed)
            self.assertEqual(len(report["checkpoints"]), 3)
