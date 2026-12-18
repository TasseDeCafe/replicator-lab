"""One serial queue. Only the trusted worker can return a verified result."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from life import digest, require, write_mc
from research import agent
from research.certify import DEPTH, FAMILY
from research.journal import enqueue, summary
from research.opening import component
from verify import Mismatch

HERE = Path(__file__).resolve().parent


def worker(script, directory, args=(), request=None, timeout=None):
    command = [sys.executable, "-I", str(HERE / script), *map(str, args)]
    process = subprocess.Popen(command, cwd=directory, text=True, start_new_session=True,
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        out, err = process.communicate(json.dumps(request), timeout=timeout)
    except BaseException:
        # Include the worker's active bgolly process on pause or cancellation.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()
        raise
    if process.returncode:
        raise RuntimeError(err[-1500:] or f"{script} exited {process.returncode}")
    return out


def evaluate(lab, spec, directory, timings, reserve):
    @contextmanager
    def stage(name):
        start = time.monotonic()
        try:
            yield
        finally:
            timings[name] = time.monotonic() - start

    result = {}
    try:
        with stage("geometry"):
            if spec.get("family", FAMILY) != FAMILY:
                return "unsupported", "No reviewed verifier for this architecture", result
            plan = lab.plan(spec)
            result.update(estimated_width=lab.width-plan.trim, generations=plan.cycle,
                          conditional_floor=lab.limits["optimistic_width"] - spec["gain"] // 8,
                          pulses=len(plan.times))
        with stage("component"):
            component(lab.engine, spec["pulses"], result)
        with stage("context"):
            lab.context(spec, plan)
        with stage("assembly"):
            seed = lab.loop.assemble(plan.times, plan.trim)
            identifier = digest(seed)
            relative = Path("patterns") / (identifier + ".mc")
            path = directory / relative
            path.parent.mkdir(exist_ok=True)
            write_mc(path, seed)
            result.update(pattern=str(relative), seed_sha256=identifier, trim=plan.trim)
        if not reserve():
            return "deferred", "Independent check budget exhausted", result
        with stage("verify"):
            request = dict(path=str(path.resolve()), family=FAMILY, trim=plan.trim,
                           memory=lab.engine.memory, timeout=lab.engine.timeout)
            checked = json.loads(worker("certify.py", directory, request=request))
            status = checked.pop("status")
            require(status in ("verified", "rejected", "timeout", "unsupported"),
                    "Unknown verifier response")
            if status == "verified":
                checks = checked["checkpoints"]
                require(checked["seed_sha256"] == identifier and len(checks) == DEPTH
                        and checked["generations"] == plan.cycle and checked["lap_sha256"]
                        and all(c["copy"] == i and c["generation"] == i * plan.cycle
                                and c["state_sha256"] for i, c in enumerate(checks, 1)),
                        "Wrong independent result")
            reason = checked.pop("reason", None)
            return status, reason, dict(result, **checked)
    except Mismatch as error:
        return "rejected", str(error), result


def perform(db, directory, lab, row, checks):
    timings = {}
    trial = row["id"]

    def reserve():
        with db:
            used = db.execute("SELECT count(*) FROM attempts WHERE stage='verify'").fetchone()[0]
            if used >= checks:
                return False
            db.execute("INSERT INTO attempts(trial,stage,status) VALUES(?,'verify','started')",
                       (trial,))
        return True

    try:
        status, reason, result = evaluate(lab, json.loads(row["spec"]), directory, timings, reserve)
    except subprocess.TimeoutExpired as error:
        status, reason, result = "timeout", str(error), {}
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.CalledProcessError) as error:
        status, reason, result = "infrastructure", str(error), {}
    stage = next(reversed(timings))
    with db:
        db.execute("""UPDATE trials SET status=?,stage=?,reason=?,timing=?,result=? WHERE id=?""",
                   (status, stage, reason, json.dumps(timings), json.dumps(result), trial))
        if stage == "verify":
            db.execute("""UPDATE attempts SET status=?,reason=?,seconds=? WHERE rowid=(
                          SELECT max(rowid) FROM attempts WHERE trial=? AND stage='verify')""",
                       (status, reason, sum(timings.values()), trial))
        else:
            db.execute("INSERT INTO attempts VALUES(?,?,?,?,?)",
                       (trial, stage, status, reason, sum(timings.values())))
    if status in ("timeout", "infrastructure"):
        raise RuntimeError(f"Trial {trial} {status} in {stage}. Resume to retry. {reason}")
    if trial % 100 == 0 or status != "rejected":
        print(f"Trial {trial}  {stage}  {status}", flush=True)


def turn(db, directory, config, model, replies):
    data = summary(db)
    remaining = data["remaining"]
    if not remaining["calls"]:
        return "call limit"
    number = len(data["history"]) + 1
    parent = next((t["id"] for t in reversed(data["history"]) if t["patch_sha256"]), None)
    message = agent.prompt(data)
    filename = f"{number:02d}.json"
    source = (replies or directory) / filename
    prompt = json.dumps(message, indent=2)
    if not model and not source.exists():
        path = directory / f"{number:02d}.prompt.json"
        path.write_text(prompt)
        return f"awaiting agent response at {source} (prompt in {path})"
    start = time.monotonic()
    with db:
        db.execute("INSERT INTO turns(id,parent,prompt,error) VALUES(?,?,?,'interrupted')",
                   (number, parent, prompt))
    raw = None
    try:
        if model:
            raw = agent.ask(model, message, config["timeout"])
        else:
            require(source.stat().st_size <= 65536, "Oversized agent response")
            raw = source.read_text()
        answer = json.loads(raw)
        agent.validate(answer)
        exp = answer["experiment"]
        patch = None
        rows = []
        if exp:
            require(remaining["variants"] > 0, "Variant budget exhausted")
            folder = directory / f"experiment-{number:02d}"
            folder.mkdir(exist_ok=True)
            path = folder / "generate.sql"
            path.write_text(exp["sql"])
            patch = hashlib.sha256(path.read_bytes()).hexdigest()
            output = worker("generator.py", folder, (config["seed"], remaining["variants"]),
                            timeout=min(config["timeout"], 15))
            rows = [json.loads(line) for line in output.splitlines()]
            require(rows, "Generator returned no candidates")
            if exp.get("family", FAMILY) != FAMILY:
                for _, spec in rows:
                    spec["family"] = exp["family"]
        with db:
            enqueue(db, number, config["version"], rows)
            db.execute("UPDATE turns SET answer=?,error=NULL,seconds=?,patch=? WHERE id=?",
                       (raw, time.monotonic()-start, patch, number))
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        with db:
            db.execute("UPDATE turns SET answer=?,error=?,seconds=? WHERE id=?",
                       (raw, str(error), time.monotonic()-start, number))
        if isinstance(error, OSError):
            raise
        print(f"Turn {number} failed: {error}", flush=True)
        return None  # The next model turn can repair its query using the diagnostic.
    print(f"Turn {number}  {len(rows)} variations  {answer['next']}", flush=True)
    return None if rows else "review complete"


def run(db, directory, lab, config, model, replies):
    while True:
        row = db.execute("""SELECT * FROM trials WHERE status IN ('pending','timeout','infrastructure')
                            ORDER BY id LIMIT 1""").fetchone()
        if row:
            perform(db, directory, lab, row, config["checks"])
            continue
        last = db.execute("SELECT patch,error FROM turns ORDER BY id DESC LIMIT 1").fetchone()
        if last and not last["error"] and not last["patch"]:
            return "review complete"
        outcome = turn(db, directory, config, model, replies)
        if outcome:
            return outcome
