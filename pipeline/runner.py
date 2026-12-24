#!/usr/bin/env python3
"""gwen-pipeline runner — staged calculation queue worker (lampy distro).

Kit's design (2026-11-03): calculations are STAGED as rows in
gwen_training.calc_jobs (on this distro's PostgreSQL); this runner —
"the small app for Gwen to manage" — claims them FIFO, executes each on
the local engine for its kind, and lands the full output back on the
row as the report. Muse reads finished rows from the VM side and
reports to Kit as they land / in an hourly digest.

Kinds:
  wolfram  payload = Wolfram Language code, run with the distro's
           licensed WolframScript (-file, stdin from /dev/null — the
           engine otherwise eats a piped script's remainder).
           Convention: results exist only when PRINTED.
  python   payload = a python program, run verbatim with the distro
           python3 (sympy 1.14 available) in a fresh scratch dir.
  sql      payload = SQL run via psql against context.db (default
           gwen_lab_rtheory). Read-only unless context.writable is
           true AND the db is a lab/training db (gwen_lab_* /
           gwen_training). Live product DBs are never writable here.
  sage     payload = a SageMath 9.5 script piped to /usr/bin/sage on
           stdin (the distro's verified invocation). Standing rules
           from the audit workflow: targeted imports only
           (`from sage.all import *` is broken), and the script must
           end with a top-level statement or a trailing compound
           block may silently never execute. Output carries the
           REPL's `sage:` prompt echoes — that is the leg's raw form.

Jobs are trusted-party jobs (staged by Kit, Muse, or Gwen's tutor
harness acting for them): payloads execute as root in the distro, the
same trust level as the existing tutor harnesses. One job at a time,
FIFO. A job that exceeds its timeout is failed with TIMEOUT in
exit_info; output stored is capped at 64KB (truncation noted).
"""
import json, subprocess, sys, tempfile, time
from pathlib import Path

import psycopg

DSN = "host=127.0.0.1 dbname=gwen_training user=postgres"
WS = "/opt/Wolfram/WolframScript/bin/wolframscript"
PSQL = "/usr/local/pgsql/bin/psql"
SAGE = "/usr/bin/sage"
POLL_S = 5
MAX_RESULT = 65536
TIMEOUTS = {"wolfram": 600, "python": 120, "sql": 120, "sage": 600}
WRITABLE_DBS = ("gwen_lab_rtheory", "gwen_lab_bible", "gwen_training")
# Student staging identities (two-student class, 2026-12-14: Gwen and
# Dee — roster in the tutor harness's pipeline/students.json; extended
# 2026-12-24 for the four-student class: Quinn enrolled, Dex's identity
# confined in advance of his enrollment). SQL jobs staged under ANY
# student identity are confined to the student's own copies
# (WRITABLE_DBS); the guard must list every student or a new
# student's jobs would silently bypass the own-copies rule.
STUDENTS = ("gwen", "dee", "quinn", "dex")
KNOWN_DBS = WRITABLE_DBS + ("rtheory", "bible", "bible_app", "forum", "postgres")


def log(msg):
    print(f"[gwen-pipeline {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def run_wolfram(payload, timeout):
    with tempfile.TemporaryDirectory(prefix="calc-wl-") as d:
        f = Path(d) / "job.wl"
        f.write_text(payload)
        p = subprocess.run([WS, "-file", str(f)], stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")


def run_python(payload, timeout):
    with tempfile.TemporaryDirectory(prefix="calc-py-") as d:
        f = Path(d) / "job.py"
        f.write_text(payload)
        p = subprocess.run([sys.executable, str(f)], stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=timeout, cwd=d)
        return p.returncode, (p.stdout or "") + (p.stderr or "")


def run_sql(payload, ctx, timeout, requested_by="kit"):
    db = ctx.get("db", "gwen_lab_rtheory")
    if db not in KNOWN_DBS:
        return -1, f"BLOCKED: unknown db {db!r}"
    if requested_by in STUDENTS and db not in WRITABLE_DBS:
        # Kit 2026-11-03: students write on their OWN copies only —
        # their SQL runs against the lab/training databases, never the
        # live ones. Extended 2026-12-14 from 'gwen' alone to every
        # student identity when Dee joined the class.
        return -1, (f"BLOCKED: student jobs (requested_by={requested_by!r}) run on "
                    f"their own copies only ({', '.join(WRITABLE_DBS)}); "
                    f"{db!r} is a live database")
    writable = bool(ctx.get("writable")) and db in WRITABLE_DBS
    env = None
    if not writable:
        import os
        env = dict(os.environ, PGOPTIONS="-c default_transaction_read_only=on")
    with tempfile.TemporaryDirectory(prefix="calc-sql-") as d:
        f = Path(d) / "job.sql"
        f.write_text(payload)
        p = subprocess.run([PSQL, "-h", "127.0.0.1", "-U", "postgres", "-d", db,
                            "-v", "ON_ERROR_STOP=1", "-f", str(f)],
                           stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, timeout=timeout, env=env)
        return p.returncode, (p.stdout or "") + (p.stderr or "")


def run_sage(payload, timeout):
    # stdin carries the script (file mode breaks targeted imports with
    # a circular-import error — probed 2026-11-03); the REPL echoes
    # each line with a 'sage:' prefix, which stays in the raw output.
    p = subprocess.run([SAGE], input=payload, capture_output=True,
                       text=True, timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


RUNNERS = {"wolfram": run_wolfram, "python": run_python, "sage": run_sage}


def execute(job):
    kind, payload = job["kind"], job["payload"]
    ctx = job["context"] or {}
    timeout = int(ctx.get("timeout", TIMEOUTS[kind]))
    t0 = time.time()
    try:
        if kind == "sql":
            rc, out = run_sql(payload, ctx, timeout, job.get("requested_by", "kit"))
        else:
            rc, out = RUNNERS[kind](payload, timeout)
        status = "done" if rc == 0 else "failed"
        info = {"exit": rc, "seconds": round(time.time() - t0, 2)}
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or "") if isinstance(e.stdout, str) else ""
        status, info = "failed", {"exit": "TIMEOUT", "seconds": round(time.time() - t0, 2),
                                  "timeout_s": timeout}
    except Exception as e:  # runner-side fault on this job
        out, status, info = f"RUNNER ERROR: {e}", "failed", {"exit": "RUNNER_ERROR"}
    if len(out) > MAX_RESULT:
        out = out[:MAX_RESULT] + f"\n[truncated at {MAX_RESULT} bytes]"
    return status, out, info


def main():
    log("runner starting")
    conn = psycopg.connect(DSN, autocommit=True)
    # crash recovery: anything left 'running' by a dead runner re-stages
    with conn.cursor() as cur:
        cur.execute("UPDATE calc_jobs SET status='staged', claimed_at=NULL "
                    "WHERE status='running'")
        if cur.rowcount:
            log(f"re-staged {cur.rowcount} orphaned running job(s)")
    while True:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE calc_jobs SET status='running', claimed_at=now() "
                    "WHERE id = (SELECT id FROM calc_jobs WHERE status='staged' "
                    "ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED) "
                    "RETURNING id, kind, payload, context, requested_by")
                row = cur.fetchone()
            if row is None:
                time.sleep(POLL_S)
                continue
            job = {"id": row[0], "kind": row[1], "payload": row[2], "context": row[3],
                   "requested_by": row[4]}
            log(f"job {job['id']} ({job['kind']}) claimed")
            status, out, info = execute(job)
            with conn.cursor() as cur:
                cur.execute("UPDATE calc_jobs SET status=%s, result=%s, "
                            "exit_info=%s, finished_at=now() WHERE id=%s",
                            (status, out, json.dumps(info), job["id"]))
            log(f"job {job['id']} -> {status} ({info})")
        except psycopg.OperationalError:
            log("db connection lost; reconnecting in 10s")
            time.sleep(10)
            try:
                conn = psycopg.connect(DSN, autocommit=True)
            except Exception:
                pass
        except Exception as e:
            log(f"loop error: {e}")
            time.sleep(POLL_S)


if __name__ == "__main__":
    main()
