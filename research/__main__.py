"""Run, resume, inspect or replay a bounded May 8 research campaign."""
import argparse
from contextlib import closing, contextmanager
import fcntl
import json
from pathlib import Path
import signal
import subprocess
import tempfile
import time

from life import Engine, digest, require
from loop import Loop
from research.journal import connect, fingerprint, references, report, revision, summary
from research.opening import OpeningLab, evolve
from research.runner import evaluate, run


class Pause(BaseException):
    pass


@contextmanager
def deadline(seconds):
    def pause(signum, frame):
        raise Pause("deadline" if signum == signal.SIGALRM else "cancelled")

    handlers = {sig: signal.signal(sig, pause) for sig in (signal.SIGALRM, signal.SIGTERM)}
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        for sig, old in handlers.items():
            signal.signal(sig, old)


def replay(db, lab, trial, prefix):
    row = db.execute("SELECT * FROM trials WHERE id=?", (trial,)).fetchone()
    require(row and row["status"] in ("rejected", "verified"), "Select a completed trial")
    spec = json.loads(row["spec"])
    if prefix is not None:
        require(1 <= prefix <= len(spec["pulses"]), "Invalid prefix length")
        cells = evolve(lab.engine, spec["pulses"][:prefix], 17000)
        print(json.dumps(dict(id=trial, prefix=prefix, ticks=17000, cells=sorted(cells),
                              state_sha256=digest(cells))))
        return
    timings = {}
    with tempfile.TemporaryDirectory() as work:
        status, reason, result = evaluate(lab, spec, Path(work), timings,
                                          lambda: True)
    require((status, reason, result) == (row["status"], row["reason"], json.loads(row["result"])),
            f"Replay differs from recorded trial {trial}: {status}, {reason}")
    print(json.dumps(dict(id=trial, status=status, reason=reason, seconds=timings, result=result)))


def execute(args, db):
    if args.action == "report":
        if args.json:
            print(json.dumps(summary(db), indent=2))
        else:
            report(db)
        return
    creating = args.action == "run"
    if creating:
        config = {k: getattr(args, k) for k in ("goal", "target", "calls", "variants", "checks",
                                                "memory", "timeout", "seed")}
        engine = Engine(config["memory"], config["timeout"])
        config.update(revision=revision(engine), references=references(), bounds=None)
        config["version"] = fingerprint(config["revision"])
        with db:
            db.execute("INSERT INTO config VALUES(?)", (json.dumps(config),))
    else:
        config = json.loads(db.execute("SELECT data FROM config").fetchone()[0])
        engine = Engine(config["memory"], config["timeout"])
        require(fingerprint(revision(engine)) == config["version"],
                "Inputs, simulator, method or verification changed. Use the original revision or a new journal")
    if args.action == "replay":
        with deadline(args.seconds):
            replay(db, OpeningLab(Loop.load(engine), config["target"]), args.trial, args.prefix)
        return

    start = time.monotonic()
    with db:
        actor = args.model or str(args.replies or "file")
        if args.add_checks:
            config["checks"] += args.add_checks
            db.execute("UPDATE config SET data=?", (json.dumps(config),))
            db.execute("UPDATE trials SET status='pending' WHERE status='deferred'")
        run_id = db.execute("""INSERT INTO runs(seconds,actor,checks_added,outcome)
                               VALUES(?,?,?,'interrupted')""",
                            (args.seconds, actor, args.add_checks)).lastrowid
    outcome = "error"
    try:
        with deadline(args.seconds):
            lab = OpeningLab(Loop.load(engine), config["target"])
            if not config["bounds"]:
                config.update(bounds=lab.limits, simulator=engine.version)
                with db:
                    db.execute("UPDATE config SET data=?", (json.dumps(config),))
            outcome = run(db, args.directory, lab, config, args.model, args.replies)
    except (Pause, KeyboardInterrupt) as error:
        outcome = str(error) or "cancelled"
    finally:
        with db:
            db.execute("UPDATE runs SET outcome=?,elapsed=? WHERE id=?",
                       (outcome, time.monotonic()-start, run_id))
    print(outcome)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("run", "resume", "report", "replay"):
        p = commands.add_parser(action)
        p.add_argument("directory", type=Path)
        if action == "report":
            p.add_argument("--json", action="store_true")
            continue
        p.add_argument("--seconds", type=int, default=300, help="wall clock for this invocation")
        if action == "replay":
            p.add_argument("trial", type=int)
            p.add_argument("--prefix", type=int, help="inspect only the first N pulses at tick 17000")
            continue
        actor = p.add_mutually_exclusive_group()
        actor.add_argument("--model", help="model at RESEARCH_BASE_URL (OpenAI-compatible)")
        actor.add_argument("--replies", type=Path, help="directory of agent replies, 01.json etc.")
        if action == "resume":
            p.add_argument("--add-checks", type=int, default=0,
                           help="extend the verification budget and retry deferred trials")
        if action == "run":
            p.set_defaults(add_checks=0)
            p.add_argument("--goal", required=True)
            p.add_argument("--target", type=int, default=30000)
            p.add_argument("--seed", type=int, default=1)
            p.add_argument("--calls", type=int, default=3)
            p.add_argument("--variants", type=int, default=2000)
            p.add_argument("--checks", type=int, default=1)
            p.add_argument("--memory", type=int, default=512, help="HashLife cache in MB")
            p.add_argument("--timeout", type=int, default=180, help="per simulator or model call")
    args = parser.parse_args()
    if args.action != "report" and args.seconds <= 0:
        parser.error("Use a positive time budget")
    if args.action == "resume" and args.add_checks < 0:
        parser.error("Additional checks must be nonnegative")
    if args.action == "run":
        if not (1 <= args.calls <= 50 and 1 <= args.variants <= 10000 and args.checks >= 0
                and 16 <= args.memory <= 4096 and args.timeout > 0):
            parser.error("Use 1..50 calls, 1..10000 variants, >=0 checks, 16..4096 MB and a positive timeout")
        args.directory.mkdir(parents=True, exist_ok=True)
    try:
        with closing(connect(args.directory, args.action == "run")) as db:
            if args.action == "report":
                execute(args, db)
            else:
                with (args.directory / "lock").open("a") as lock:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    execute(args, db)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError, Pause, KeyboardInterrupt) as error:
        parser.exit(1, f"{error or 'cancelled'}\n")


if __name__ == "__main__":
    main()
