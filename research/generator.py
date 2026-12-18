"""Run an agent's generator as one read-only query on an isolated SQLite database."""
import json
from pathlib import Path
import sqlite3
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compiler import PUSHES
from research.opening import NEXT, OPENING, PUSHES_308

FUNCTIONS = {"abs", "round", "min", "max", "count", "sum", "avg", "group_concat",
             "coalesce", "ifnull", "length", "substr", "replace", "trim", "row_number",
             "lag", "lead", "dense_rank", "rank", "cast", "iif", "total", "nullif"}


def authorize(action, arg1, arg2, database, trigger):
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_RECURSIVE):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and arg2.lower() in FUNCTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def rows(sql, seed, budget):
    db = sqlite3.connect(":memory:")
    db.executescript("""
        PRAGMA temp_store=MEMORY;
        CREATE TABLE opening(i INTEGER PRIMARY KEY, t, gap, push, step);
        CREATE TABLE pushes(push, step, gap);
        CREATE TABLE numbers(n INTEGER PRIMARY KEY);
        CREATE TABLE settings(seed, arrival, budget);
    """)
    i = 0
    for push in PUSHES_308:
        for step, gap in enumerate(PUSHES[push]):
            db.execute("INSERT INTO opening VALUES(?,?,?,?,?)", (i, OPENING[i], gap, push, step))
            i += 1
    db.executemany("INSERT INTO pushes VALUES(?,?,?)",
                   ((p, j, g) for p, gaps in PUSHES.items() for j, g in enumerate(gaps)))
    db.executemany("INSERT INTO numbers VALUES(?)", ((n,) for n in range(-256, 257)))
    db.execute("INSERT INTO settings VALUES(?,?,?)", (seed, NEXT, budget))
    db.set_authorizer(authorize)
    try:
        for label, weight, gain, csv in db.execute(sql):
            if (not isinstance(label, str) or len(label) > 128 or
                    type(weight) != int or weight not in (0, 60, 150) or
                    type(gain) != int or abs(gain) > 20000 or
                    not isinstance(csv, str) or len(csv) > 2048):
                raise ValueError("Invalid generator output. Check label, weight, gain and pulse CSV")
            pulses = list(map(int, csv.split(",")))
            if len(pulses) > 160 or any(abs(t) > 30000 for t in pulses):
                raise ValueError("Opening exceeds lab size")
            yield label, dict(weight=weight, gain=gain, pulses=pulses)
            budget -= 1
            if budget == 0:
                return
    finally:
        db.close()


if __name__ == "__main__":
    # Process-wide SQLite limits apply only to this disposable interpreter.
    sqlite3.connect(":memory:").execute("PRAGMA hard_heap_limit=33554432")
    try:
        for row in rows(Path("generate.sql").read_text(), int(sys.argv[1]), int(sys.argv[2])):
            print(json.dumps(row))
    except (sqlite3.Error, ValueError, MemoryError) as error:
        sys.exit(f"Generator failed: {error}")
