"""Campaign regressions. Temporary journals only, no network or model required."""
from dataclasses import replace
from io import BytesIO
from itertools import accumulate
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from compiler import PUSHES, library
from life import Engine, bounds, digest, read_mc
from loop import DATA, Loop
from research.certify import certify
from research.generator import rows
from research.journal import connect, enqueue, frontier, stats, summary
from research.opening import (OLD_SAVING, OPENING, OpeningLab, component, limits, stream)
from research.runner import perform, run
from verify import Mismatch

DEMO = DATA.parent / "experiments" / "opening"


def control(weight=0):
    return dict(pulses=OPENING.copy(), weight=weight, gain=0)


class ResearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = Engine()
        cls.loop = Loop.load(cls.engine)
        cls.lab = OpeningLab(cls.loop, 30000)

    def test_conditional_bounds(self):
        b = self.lab.limits
        self.assertEqual((b["intervals"], b["fixed"], b["outputs"]), (2237, 8827, 548))
        self.assertEqual((b["optimistic_width"], b["all_three_width"]), (36232, 33487))
        self.assertEqual((b["available_intervals"], b["max_three_outputs"]), (1411, 470))
        key = "NE black odd"
        # Alter only the available library, leaving decoded pulse timings unchanged.
        book = library()
        book[key].append(replace(book[key][0], consumed=3, gaps=(999999,)))
        changed = limits(self.loop.times, bounds(self.loop.original)[0], 30000, book=book)
        self.assertEqual(changed["optimistic_width"], 33487)

    def test_block_controls_and_neighbor_failure(self):
        old = list(accumulate(PUSHES[44] * 7, initial=0))[:-1]
        for pulses in (old, OPENING):
            component(self.engine, pulses)
        altered = OPENING.copy()
        altered[1] += 1
        self.assertEqual(len(stream(altered)), len(stream(OPENING)))
        with self.assertRaisesRegex(Mismatch, "opening"):
            component(self.engine, altered)
        for spec in [dict(pulses=old, gain=-OLD_SAVING, weight=0), *map(control, (0, 60, 150))]:
            self.lab.context(spec, self.lab.plan(spec))
        # Change only a *following* instruction. The component above is still exact.
        spec = control()
        plan = self.lab.plan(spec)
        plan.times[len(OPENING)+1] += 1
        with self.assertRaisesRegex(Mismatch, "neighboring construction: .* missing"):
            self.lab.context(spec, plan)

    def test_geometry_and_architecture(self):
        with self.assertRaisesRegex(Mismatch, "closure"):
            self.lab.plan(dict(control(), gain=1))
        with self.assertRaisesRegex(Mismatch, "spacing"):
            self.lab.plan(dict(control(), gain=120))
        self.assertEqual(certify(None, "other", 0, 64, 10)["status"], "unsupported")

    def test_generators_and_cache(self):
        with tempfile.TemporaryDirectory() as work:
            db = connect(Path(work), True)
            for i in [1, 2]:
                sql = json.loads((DEMO / f"{i:02}.json").read_text())["experiment"]["sql"]
                enqueue(db, i, "version1", rows(sql, 1, 2000))
            result = stats(db)
            self.assertEqual((result["variations"], result["unique"], result["cache_hits"]),
                             (1969, 1954, 15))
            self.assertEqual(stats(db, 2)["cache_hits"], 1)
            self.assertEqual(stats(db, 2)["new"], 903)
            enqueue(db, 3, "version2", [("control", control())])
            self.assertEqual(stats(db)["unique"], 1955)
            db.close()
        for sql in ["DELETE FROM opening", "ATTACH DATABASE ':memory:' AS b",
                    "SELECT random()", "SELECT load_extension('file')"]:
            with self.assertRaises(sqlite3.Error):
                list(rows(sql, 1, 1))

    def test_model_round_trip_and_resume(self):
        # Exercise the unattended path with a deterministic transport double.
        answer = json.loads((DEMO / "01.json").read_text())
        answer["experiment"]["sql"] = "SELECT 'bad',0,1,'0,125' UNION ALL SELECT 'duplicate',0,1,'0,125'"
        review = dict(answer, experiment=None)
        with tempfile.TemporaryDirectory() as work:
            directory = Path(work)
            config = dict(version="v", calls=2, variants=2, checks=1, timeout=10, seed=4)
            db = connect(directory, True)
            db.execute("INSERT INTO config VALUES(?)", (json.dumps(config),))
            responses = [BytesIO(json.dumps({"choices": [{"message": {"content": json.dumps(a)}}]})
                                 .encode()) for a in (answer, review)]
            with patch("research.agent.urlopen", side_effect=responses) as transport:
                self.assertEqual(run(db, directory, self.lab, config, "test", None), "review complete")
                self.assertEqual(transport.call_count, 2)
                request = json.loads(transport.call_args.args[0].data)
                self.assertEqual(request["model"], "test")
                prior = json.loads(request["messages"][0]["content"])["research"]
                self.assertEqual(prior["totals"]["rejections"], {"geometry": 1})
                self.assertEqual(prior["totals"]["cache_hits"], 1)
            db.close()
            db = connect(directory)
            with patch("research.agent.ask", side_effect=AssertionError):
                run(db, directory, self.lab, config, "test", None)
                self.assertEqual(db.execute("SELECT count(*) FROM attempts").fetchone()[0], 1)
                self.assertEqual(summary(db)["leaderboard"], [])
            db.close()

    def test_cli_restart_and_replay(self):
        def cli(*args):
            return subprocess.run([sys.executable, "-m", "research", *args],
                                  cwd=DATA.parent, text=True, capture_output=True, check=True).stdout

        with tempfile.TemporaryDirectory() as work:
            directory = Path(work)
            answer = json.loads((DEMO / "01.json").read_text())
            answer["experiment"]["sql"] = "SELECT 'bad',0,1,'0,125'"
            (directory / "01.json").write_text(json.dumps(answer))
            self.assertIn("awaiting agent", cli("run", work, "--goal", "negative control",
                                                "--variants", "1", "--calls", "2"))
            message = json.loads((directory / "02.prompt.json").read_text())
            self.assertEqual(message["research"]["totals"]["rejections"], {"geometry": 1})
            (directory / "02.json").write_text(json.dumps(dict(answer, experiment=None)))
            self.assertIn("review complete", cli("resume", work))
            self.assertEqual(json.loads(cli("replay", work, "1"))["status"], "rejected")
            data = json.loads(cli("report", work, "--json"))
            self.assertEqual(len(data["runs"]), 2)
            self.assertEqual(data["history"][1]["parent"], 1)
            self.assertEqual(data["totals"]["full_avoided"], 1)
            self.assertFalse(data["verified"])
            db = connect(directory)
            self.assertEqual(db.execute("SELECT count(*) FROM attempts").fetchone()[0], 1)
            db.close()

    def test_repair_evidence(self):
        sql = json.loads((DEMO / "02.json").read_text())["experiment"]["sql"]
        label, spec = next(rows(sql, 1, 1))
        self.assertEqual(label, "repair 0,0")
        evidence = {}
        with self.assertRaisesRegex(Mismatch, "0 missing, 7 extra"):
            component(self.engine, spec["pulses"], evidence)
        self.assertEqual(len(evidence["residue"]), 7)
        self.assertEqual(evidence["missing"], 0)

    def test_early_gap_sweep(self):
        sql = json.loads((DEMO.parent / "early" / "01.json").read_text())["experiment"]["sql"]
        variations = list(rows(sql, 1, 4000))
        self.assertEqual(len(variations), 3674)
        self.assertEqual(len({tuple(s["pulses"]) for _, s in variations}), len(variations))
        label, spec = variations[3077]
        self.assertEqual(label, "pivot 55 gaps 2,-1")
        self.lab.plan(spec)
        with self.assertRaisesRegex(Mismatch, "0 missing, 11 extra"):
            component(self.engine, spec["pulses"])

    def test_retry_and_independent_promotion(self):
        with tempfile.TemporaryDirectory() as work:
            directory = Path(work)
            db = connect(directory, True)
            enqueue(db, 1, "v", [("control", control())])
            row = db.execute("SELECT * FROM trials").fetchone()
            for error, status in [(subprocess.TimeoutExpired("bgolly", 1), "timeout"),
                                  (OSError("missing bgolly"), "infrastructure")]:
                with patch("research.runner.component", side_effect=error):
                    with self.assertRaisesRegex(RuntimeError, status):
                        perform(db, directory, self.lab, row, 0)
                    self.assertEqual(stats(db)["status"], {status: 1})
            perform(db, directory, self.lab, row, 0)
            self.assertEqual(stats(db)["status"], {"deferred": 1})
            path = next((directory / "patterns").glob("*.mc"))
            self.assertEqual(digest(read_mc(path)), path.stem)
            with patch("research.runner.worker", return_value=json.dumps(
                    dict(status="verified", seed_sha256=path.stem, checkpoints=[{}]))):
                with self.assertRaisesRegex(RuntimeError, "infrastructure"):
                    perform(db, directory, self.lab, row, 1)
            self.assertEqual(stats(db)["status"], {"infrastructure": 1})
            db.close()

    def test_trade_offs(self):
        a = dict(width=10, height=8, population=8, generations=8)
        b = dict(a, width=11, population=7)
        self.assertEqual(frontier([dict(a, height=9), b, a]), [a, b])
