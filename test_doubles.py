"""The saved route must still compile to the shortest loop, cell for cell."""
import json
import unittest

from experiments.doubles.rebuild import HERE, build
from life import Engine, read_mc


class DoublesTests(unittest.TestCase):
    def test_rebuild(self):
        data = json.loads((HERE / "route.json").read_text())
        plan, seed = build(Engine(), data["route"], data["recipes"])
        self.assertEqual(seed, read_mc(HERE / f"{data['name']}.mc"))
        self.assertEqual(plan.cycle, 468745)
        self.assertGreaterEqual(min(b-a for a, b in zip(plan.times, plan.times[1:])), 90)


if __name__ == "__main__":
    unittest.main()
