"""Append experiment history and atomically queue deterministic, deduplicated trials."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sqlite3

from life import digest, read_mc
from loop import DATA
from research.certify import DEPTH

ROOT = DATA.parent
SCORES = ("width", "height", "population", "generations")


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def revision(engine):
    files = [ROOT / f for f in ("life.py", "loop.py", "compiler.py", "verify.py",
                                "data/may8.mc", "data/sc90b5p120-gliders.txt")]
    files.extend(sorted((ROOT / "research").glob("*.py")))
    return dict(files={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in files}, bgolly=hashlib.sha256(Path(engine.binary).read_bytes()).hexdigest(),
                sqlite=sqlite3.sqlite_version, depth=DEPTH)


def references():
    records = []
    for path in sorted((ROOT / "results").glob("*.json")):
        result = json.loads(path.read_text())
        if (result["status"] == "passed" and len(result["checkpoints"]) >= DEPTH and
                digest(read_mc(path.with_suffix(".mc"))) == result["seed_sha256"]):
            records.append({k: result[k] for k in ("name", *SCORES)})
    return records


def frontier(verified):
    def dominates(a, b):
        return all(a[k] <= b[k] for k in SCORES) and any(a[k] < b[k] for k in SCORES)
    return sorted([b for b in verified if not any(dominates(a, b) for a in verified)],
                  key=lambda r: tuple(r[k] for k in SCORES))


def connect(directory, create=False):
    path = directory / "journal.sqlite"
    if create == path.exists():
        raise ValueError("Journal already exists. Use resume" if create else "Journal not found")
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    if create:
        db.executescript("""
            CREATE TABLE config(data TEXT);
            CREATE TABLE runs(id INTEGER PRIMARY KEY, started DEFAULT CURRENT_TIMESTAMP,
                              seconds REAL, actor TEXT, checks_added INTEGER, outcome TEXT, elapsed REAL);
            CREATE TABLE turns(id INTEGER PRIMARY KEY, parent INTEGER, prompt TEXT, answer TEXT,
                               error TEXT, seconds REAL, patch TEXT);
            CREATE TABLE trials(id INTEGER PRIMARY KEY, key TEXT UNIQUE, spec TEXT,
                                status TEXT DEFAULT 'pending', stage TEXT, reason TEXT,
                                timing TEXT DEFAULT '{}', result TEXT DEFAULT '{}');
            CREATE TABLE batch(turn INTEGER, label TEXT, trial INTEGER);
            CREATE INDEX by_turn ON batch(turn);
            CREATE INDEX by_trial ON batch(trial, turn);
            CREATE INDEX by_status ON trials(status);
            CREATE TABLE attempts(trial INTEGER, stage TEXT, status TEXT, reason TEXT,
                                  seconds REAL);
        """)
    return db


def enqueue(db, turn, version, rows):
    # Reuse equivalent schedules even if a different generator proposed them.
    for label, spec in rows:
        key = fingerprint([version, spec])
        db.execute("INSERT OR IGNORE INTO trials(key,spec) VALUES(?,?)", (key, json.dumps(spec)))
        db.execute("INSERT INTO batch SELECT ?,?,id FROM trials WHERE key=?", (turn, label, key))


def stats(db, turn=None):
    counts, stages, timing = Counter(), Counter(), Counter()
    samples = {}
    residues = Counter()
    nearest = []
    sql = """SELECT t.*, min(b.label) AS label, count(*) AS n,
                    (SELECT min(turn) FROM batch WHERE trial=t.id) AS first_turn
             FROM trials t JOIN batch b ON t.id=b.trial
             WHERE ? IS NULL OR b.turn=? GROUP BY t.id ORDER BY t.id"""
    total = unique = new = full = avoided = 0
    for row in db.execute(sql, (turn, turn)):
        total += row["n"]
        unique += 1
        status = row["status"]
        counts[status] += 1
        if status == "rejected":
            stages[row["stage"]] += 1
        # Show the outcomes of reused rows, but charge compute only once.
        if turn is None or turn == row["first_turn"]:
            new += 1
            timing.update(json.loads(row["timing"]))
            full += int(row["stage"] == "verify")
            avoided += int(status == "rejected" and row["stage"] != "verify")
        if row["stage"] == "component" and status == "rejected":
            result = json.loads(row["result"])
            if result["missing"] == 0:
                residues[result["extra"]] += 1
            nearest.append((result["missing"], result["extra"], row["id"], row["label"], result))
        samples.setdefault(row["stage"] or status, dict(id=row["id"], label=row["label"],
                           status=status, reason=row["reason"]))
    examples = [dict(id=i, label=label, **evidence)
                for _, _, i, label, evidence in sorted(nearest)[:3]]
    return dict(variations=total, unique=unique, new=new, cache_hits=total-new, status=dict(counts),
                rejections=dict(stages), seconds={k: round(v, 4) for k, v in timing.items()},
                full_simulations=full, full_avoided=avoided, samples=samples,
                intact_by_extra_cells=dict(residues), closest=examples)


def summary(db):
    config = json.loads(db.execute("SELECT data FROM config").fetchone()[0])
    turns = []
    for row in db.execute("SELECT * FROM turns ORDER BY id"):
        info = dict(id=row["id"], parent=row["parent"], error=row["error"],
                    seconds=row["seconds"], patch_sha256=row["patch"])
        if row["answer"]:
            try:
                info["answer"] = json.loads(row["answer"])
            except ValueError:
                pass
        if row["patch"]:
            info["results"] = stats(db, row["id"])
        turns.append(info)
    verified = [dict(id=r["id"], **json.loads(r["result"])) for r in
                db.execute("SELECT * FROM trials WHERE status='verified'")]
    totals = stats(db)
    remaining = dict(calls=config["calls"] - len(turns),
                     variants=config["variants"] - totals["variations"],
                     checks=config["checks"] - db.execute(
                         "SELECT count(*) FROM attempts WHERE stage='verify'").fetchone()[0])
    return dict(config=config, remaining=remaining, totals=totals, history=turns,
                leaderboard=frontier(verified), verified=verified,
                runs=[dict(row) for row in db.execute("SELECT * FROM runs")])


def report(db):
    data = summary(db)
    config, total = data["config"], data["totals"]
    print(config["goal"])
    print("Conditional width bounds", json.dumps(config["bounds"]))
    print("Saved references (outside this campaign)")
    for r in config["references"]:
        print(" ", r["name"], *(r[k] for k in SCORES))
    for turn in data["history"]:
        print(f"Turn {turn['id']}  parent {turn['parent']}")
        if turn["error"]:
            print(" ", turn["error"])
            continue
        answer = turn["answer"]
        for key in ("review", "would_change", "next"):
            print(f"  {key}  {answer[key]}")
        if turn["patch_sha256"]:
            exp = answer["experiment"]
            print(" ", exp["hypothesis"], exp["prediction"])
            display_stats(turn["results"])
    print("Totals")
    display_stats(total)
    print("Remaining", data["remaining"])
    print("Independently verified frontier (id, width, height, cells, generations, file)")
    for r in data["leaderboard"]:
        print(" ", r["id"], *(r[k] for k in SCORES), r["pattern"])


def display_stats(s):
    print(f"  {s['variations']} variations, {s['unique']} distinct, {s['new']} new, "
          f"{s['cache_hits']} cache hits")
    print("  Outcomes", s["status"], "rejections by stage", s["rejections"])
    print("  Stage seconds", s["seconds"])
    print(f"  {s['full_simulations']} full simulations, {s['full_avoided']} avoided")
    if s["closest"]:
        r = s["closest"][0]
        print(f"  Closest rejected block in trial {r['id']} ({r['label']}) had "
              f"{r['missing']} missing and {r['extra']} extra cells")
