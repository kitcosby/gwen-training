#!/usr/bin/env python3
"""pipeline_client.py — THE staging client for the laptop calc pipeline.

This is the stable interface the always-on workflows on this VM use to
run heavy compute legs on the laptop (Kit's transfer, 2026-11-03).
Orchestration, verification, grading and DB application stay on this
VM; the pipeline returns leg results with exactly the evidentiary
weight of the same leg run directly — no more.

Library use:
    from pipeline_client import run, stage, wait, TransportError, WaitTimeout
    r = run("wolfram", "Print[2+2]", by="io-word-sweep")
    r["status"]            # "done" | "failed"
    r["result"]            # full stored output (the leg's report)
    r["exit_info"]          # {"exit": ..., "seconds": ...}
    ids = stage_many([{"kind": "python", "code": "..."}, ...],
                     by="queue-keeper", batch_token="qkeeper-slice123")

CLI use:
    pipeline_client.py run   --kind sage --by theory-gap-closer job.py
    pipeline_client.py stage --kind sql --by sweep --db gwen_lab_rtheory q.sql
    pipeline_client.py wait  123
    (payload file "-" reads stdin)

Exit codes (CLI): 0 = job done; 1 = job FAILED (its output, e.g. the
traceback, is printed on stdout — the error is the report); 3 =
TRANSPORT_ERROR (laptop/DB unreachable — printed on stderr, NOTHING is
printed on stdout; a transport failure is never a result); 4 =
WAIT_TIMEOUT (job still running; wait again by id).

Kinds: wolfram | python | sql | sage. (LiE is deliberately NOT a
pipeline kind — PROVED-grade LiE stays on lie_dispatch.py.)
SQL jobs: context db defaults to gwen_lab_rtheory, read-only unless
writable=True against a lab/training db; gwen-staged jobs are confined
to her own copies by the runner. Sage payloads follow the standing
rules: targeted imports only, script ends with a top-level statement.

Transport hardening (2026-11-11, after GPT's laptop-side investigation
of the intermittent "Connection closed by UNKNOWN port 65535" failures;
see gpt-pipeline-fix-brief-2026-11-11 and Kit's relayed report):
- Route change (2026-11-12, Kit's order): the transport wrapper is now
  lampy-ssh-mux.sh — the distro has its own Tailscale node (lampy,
  100.123.143.78) with Tailscale Serve mapping :22 to sshd-lampy, so the
  client lands directly in the distro as root. No Windows OpenSSH hop,
  no `wsl -d lampy` prefix; the remote command is plain `bash`. The
  multiplexing/retry/idempotency design below is unchanged. (Before
  this, the route ran through toetop-ssh-kitco-mux.sh as kitco on the
  Windows host.)
- The transport wrapper uses OpenSSH
  connection multiplexing (ControlMaster/ControlPersist=600), so the
  wait-polling and staging bursts reuse one authenticated connection
  instead of paying a fresh preauth handshake per operation — the
  laptop's sshd log showed preauth timeouts on exactly that path.
- Every _psql call retries transport failures with bounded exponential
  backoff + jitter (default 3 attempts). Between ssh-stage retries the
  mux master is dropped (-O exit) so a wedged master cannot poison
  the retry. Retrying an INSERT is safe because staging is idempotent
  (next point).
- Staging carries a `stage_token` in the job context (uuid by default;
  deterministic for the queue-keeper). The insert is
  INSERT ... WHERE NOT EXISTS on that token, in the same statement as
  the id read-back, so a retry after an ambiguous failure (insert
  committed, response lost) returns the existing job's id instead of
  creating a duplicate.
- stage_many() stages a whole batch in ONE remote invocation (one
  psql script, one statement per job), so an 8–11 job queue-keeper
  refill costs one connection setup per slice, not one per job.
- Q-01 source pinning (CANDIDATE, 2026-12-09): staging also records
  `source_id`, `source_revision` and `payload_sha256` in the job
  context, so a calc_jobs row pins the exact source statement it ran.
  Adapter-level only — context is a jsonb object read by key, and no
  schema changes. Defaults: source_id is the payload file's path,
  source_revision the git HEAD of the file's tree (else
  'unversioned'); both are overridable (--source-id/--source-revision
  or the matching stage()/stage_many() parameters).
- TransportError now names the stage that failed: [ssh] (connection /
  authentication / remote exec), [db] (psql reached but PostgreSQL
  refused or errored — e.g. the 2026-11-10 distro-reboot episode), or
  [timeout] (wrapper call exceeded its timeout). wait() tolerates
  transient transport errors while polling (up to
  WAIT_TRANSPORT_TOLERANCE_S of accumulated downtime) instead of
  abandoning a job that is in fact still running on the laptop; a
  TransportError raised out of wait() carries .job_id so the caller
  can re-wait.
"""
import argparse, base64, hashlib, json, random, re, subprocess, sys, time, uuid
from pathlib import Path

WRAPPER = Path.home() / "workspace/lampy-ssh-mux.sh"
PSQL = "/usr/local/pgsql/bin/psql"
KINDS = ("wolfram", "python", "sql", "sage")

PSQL_ATTEMPTS = 3            # per _psql call, on transport failure
BACKOFF_BASE_S = 2.0         # 2s, 4s, 8s ... + jitter, capped
BACKOFF_CAP_S = 30.0
WAIT_TRANSPORT_TOLERANCE_S = 300   # accumulated transport downtime in wait()


class TransportError(Exception):
    """The laptop/DB could not be reached or answered garbage.

    .stage is "ssh", "db", or "timeout" — which leg of the transport
    failed. .job_id is set when the error escapes wait() for a job
    that was successfully staged, so the caller can re-wait by id."""

    def __init__(self, detail, stage="ssh", job_id=None, retryable=True):
        super().__init__(f"[{stage}] {detail}")
        self.detail = detail
        self.stage = stage
        self.job_id = job_id
        # retryable=False for a genuine PostgreSQL ERROR: response —
        # the transport demonstrably worked and the SQL itself failed,
        # so backoff-retrying the identical statement cannot help.
        self.retryable = retryable


class WaitTimeout(Exception):
    def __init__(self, job_id, status):
        super().__init__(f"job {job_id} still {status}")
        self.job_id, self.status = job_id, status


def _classify(detail, returncode=None):
    d = detail.lower()
    if "connection refused" in d or "could not connect" in d or \
            "no such file or directory" in d and "5432" in d or \
            "server closed the connection" in d:
        return "db"
    if "psql:" in d or "psql failed" in d:
        return "db"
    return "ssh"


def _reset_mux():
    """Best-effort: drop the ControlMaster so the next attempt builds a
    fresh connection. Silent on any failure — the retry itself is the
    test of whether the path is back."""
    home = Path.home()
    try:
        subprocess.run(
            ["ssh", "-i", str(home / ".ssh/id_toe"),
             "-o", f"ProxyCommand={home}/workspace/toetop-ssh-proxy.sh %h %p",
             "-o", f"ControlPath={home}/.ssh/cm-lampy/cm-%r@%h-%p",
             "-O", "exit", "root@100.123.143.78"],
            capture_output=True, text=True, timeout=15)
    except Exception:
        pass


def _psql_once(sql, timeout):
    remote = f"{PSQL} -h 127.0.0.1 -U postgres -d gwen_training -tA -v ON_ERROR_STOP=1 <<'SQL'\n{sql}\nSQL\n"
    try:
        p = subprocess.run([str(WRAPPER), "bash"],
                           input=remote, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise TransportError("wrapper call timed out", stage="timeout")
    except Exception as e:
        raise TransportError(str(e), stage="ssh")
    if p.returncode != 0:
        detail = (p.stderr or p.stdout or "psql failed").strip()[:300]
        d = detail.lower()
        sql_error = ("error:" in d and "connection" not in d
                     and "closed" not in d and "refused" not in d)
        raise TransportError(detail, stage=_classify(detail, p.returncode),
                             retryable=not sql_error)
    return "\n".join(l for l in (p.stdout or "").splitlines()
                     if not l.startswith("Warning:"))


def _psql(sql, timeout=120, attempts=PSQL_ATTEMPTS):
    last = None
    for attempt in range(1, attempts + 1):
        try:
            return _psql_once(sql, timeout)
        except TransportError as e:
            last = e
            if attempt >= attempts or not e.retryable:
                break
            if e.stage == "ssh":
                _reset_mux()
            delay = min(BACKOFF_CAP_S, BACKOFF_BASE_S * (2 ** (attempt - 1))) \
                + random.uniform(0, 1.5)
            time.sleep(delay)
    suffix = f" (after {attempts} attempts)" if attempts > 1 and last.retryable else ""
    raise TransportError(f"{last.detail}{suffix}",
                         stage=last.stage, job_id=last.job_id,
                         retryable=last.retryable)


_TOKEN_OK = re.compile(r"^[A-Za-z0-9:_.\-]+$")


def _insert_stmt(kind, code, by, ctx, token, idx=None):
    """One idempotent insert statement. Emits 'idx|id' when idx is
    given (batch mode), else just 'id'."""
    if not _TOKEN_OK.match(token):
        raise ValueError(f"unsafe stage_token {token!r}")
    ctx = dict(ctx or {})
    ctx["stage_token"] = token
    b64 = base64.b64encode(code.encode()).decode()
    ctx64 = base64.b64encode(json.dumps(ctx).encode()).decode()
    by_sql = by.replace("'", "''")
    payload_sql = (
        f"'{kind}', convert_from(decode('{b64}','base64'),'UTF8'), "
        f"convert_from(decode('{ctx64}','base64'),'UTF8')::jsonb, '{by_sql}'")
    # The data-modifying WITH must stay at the TOP LEVEL of the
    # statement (PostgreSQL rejects it inside a subquery — caught by
    # the 2026-11-11 batch test), so the idx prefix is folded into the
    # final SELECT rather than wrapping the statement.
    sel = (
        "WITH ins AS ("
        "INSERT INTO calc_jobs(kind, payload, context, requested_by) "
        f"SELECT {payload_sql} "
        f"WHERE NOT EXISTS (SELECT 1 FROM calc_jobs WHERE context->>'stage_token' = '{token}') "
        "RETURNING id), "
        "allids AS (SELECT id FROM ins UNION ALL "
        f"SELECT id FROM calc_jobs WHERE context->>'stage_token' = '{token}') ")
    if idx is None:
        return sel + "SELECT id FROM allids LIMIT 1;"
    return sel + f"SELECT '{idx}|' || id FROM allids LIMIT 1;"


def _git_head_for(path):
    """HEAD commit of the git working tree containing `path`, or None
    when the path is not inside a git working tree (or git is absent).
    Read-only and best-effort: any failure means the caller falls back
    to 'unversioned'."""
    try:
        d = str(Path(path).resolve().parent)
        top = subprocess.run(["git", "-C", d, "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, timeout=10)
        if top.returncode != 0:
            return None
        head = subprocess.run(["git", "-C", d, "rev-parse", "HEAD"],
                              capture_output=True, text=True, timeout=10)
        if head.returncode != 0:
            return None
        return head.stdout.strip() or None
    except Exception:
        return None


def _pinning(code, source_id=None, source_revision=None, source_file=None):
    """Q-01 source pinning (queue suite REPORT_2026-11-12): three
    context fields recorded at staging time so a calc_jobs row pins
    the exact source statement it ran. Adapter-level only — context is
    a jsonb object and every existing consumer reads it by key with
    .get(), so the new keys are inert for the runner and the keeper.
      payload_sha256   sha256 of the exact payload text staged (UTF-8)
      source_id        explicit value, else the payload file's
                       resolved path, else 'stdin' / 'inline-payload'
      source_revision  explicit value, else the HEAD commit of the git
                       working tree containing the payload file, else
                       'unversioned'"""
    pin = {"payload_sha256": hashlib.sha256(code.encode()).hexdigest()}
    if source_id:
        pin["source_id"] = source_id
    elif source_file and source_file != "-":
        pin["source_id"] = str(Path(source_file).resolve())
    elif source_file == "-":
        pin["source_id"] = "stdin"
    else:
        pin["source_id"] = "inline-payload"
    if source_revision:
        pin["source_revision"] = source_revision
    elif source_file and source_file != "-":
        pin["source_revision"] = _git_head_for(source_file) or "unversioned"
    else:
        pin["source_revision"] = "unversioned"
    return pin


def _job_ctx(db=None, writable=False, timeout=None, pinning=None):
    ctx = {}
    if db:
        ctx["db"] = db
    if writable:
        ctx["writable"] = True
    if timeout:
        ctx["timeout"] = timeout
    if pinning:
        ctx.update(pinning)
    return ctx


def stage(kind, code, by="Muse", db=None, writable=False, timeout=None,
          stage_token=None, source_id=None, source_revision=None,
          source_file=None):
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind!r}")
    token = stage_token or f"pc-{uuid.uuid4().hex}"
    ctx = _job_ctx(db, writable, timeout,
                   _pinning(code, source_id, source_revision, source_file))
    out = _psql(_insert_stmt(kind, code, by, ctx, token))
    ids = [l.strip() for l in out.splitlines() if l.strip().isdigit()]
    if not ids:
        raise TransportError(f"staging returned no job id: {out[:200]!r}", stage="db")
    return int(ids[-1])


def stage_many(items, by="Muse", batch_token=None, token_offset=0):
    """Stage a batch of jobs in ONE remote invocation.

    items: list of dicts {kind, code, db?, writable?, timeout?,
    source_id?, source_revision?, source_file?}.
    batch_token: idempotency prefix; job i's token is
    f"{batch_token}:{token_offset+i}". Re-running the same batch with
    the same token returns the already-staged ids without duplicating
    jobs (the ambiguous-failure case). A random batch token is minted
    when none is given (no dedupe across calls in that case).
    Returns the job ids in item order."""
    if not items:
        return []
    batch_token = batch_token or f"pc-batch-{uuid.uuid4().hex}"
    stmts = []
    for i, it in enumerate(items):
        kind = it["kind"]
        if kind not in KINDS:
            raise ValueError(f"unknown kind {kind!r}")
        ctx = _job_ctx(it.get("db"), it.get("writable", False), it.get("timeout"),
                       _pinning(it["code"], it.get("source_id"),
                                it.get("source_revision"), it.get("source_file")))
        stmts.append(_insert_stmt(kind, it["code"], by, ctx,
                                  f"{batch_token}:{token_offset + i}", idx=i))
    out = _psql("\n".join(stmts), timeout=180)
    found = {}
    for line in out.splitlines():
        m = re.match(r"^(\d+)\|(\d+)$", line.strip())
        if m:
            found[int(m.group(1))] = int(m.group(2))
    if len(found) != len(items):
        missing = [i for i in range(len(items)) if i not in found]
        raise TransportError(
            f"batch staging returned {len(found)}/{len(items)} ids; missing {missing}",
            stage="db")
    return [found[i] for i in range(len(items))]


def _job_state(job_id):
    out = _psql(f"SELECT status, exit_info::text FROM calc_jobs WHERE id={int(job_id)};",
                attempts=2)
    lines = [l for l in out.splitlines() if l.strip()]
    if not lines:
        raise TransportError(f"job {job_id} not found", stage="db")
    status, _, info = lines[0].partition("|")
    try:
        exit_info = json.loads(info) if info else {}
    except json.JSONDecodeError:
        exit_info = {"raw": info}
    return status.strip(), exit_info


def _job_result(job_id):
    out = _psql(f"SELECT COALESCE(result,'') FROM calc_jobs WHERE id={int(job_id)};",
                attempts=2)
    return out[:-1] if out.endswith("\n") else out


def wait(job_id, timeout_s=1800, poll_s=10):
    t0 = time.time()
    transport_down_s = 0.0
    while True:
        try:
            status, exit_info = _job_state(job_id)
        except TransportError as e:
            # The job lives on the laptop; a transport outage here does
            # not mean it failed. Tolerate a bounded accumulated outage,
            # then surface the transport error WITH the job id so the
            # caller can re-wait instead of losing the job.
            transport_down_s += poll_s
            if transport_down_s > WAIT_TRANSPORT_TOLERANCE_S or \
                    time.time() - t0 > timeout_s:
                raise TransportError(e.detail, stage=e.stage, job_id=int(job_id))
            time.sleep(poll_s)
            continue
        if status in ("done", "failed"):
            return {"job_id": int(job_id), "status": status,
                    "result": _job_result(job_id), "exit_info": exit_info}
        if time.time() - t0 > timeout_s:
            raise WaitTimeout(job_id, status)
        time.sleep(poll_s)


def run(kind, code, by="Muse", wait_timeout=1800, **kw):
    return wait(stage(kind, code, by=by, **kw), timeout_s=wait_timeout)


def _emit(r):
    print(r["result"])
    return 0 if r["status"] == "done" else 1


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("run", "stage"):
        sp = sub.add_parser(name)
        sp.add_argument("--kind", required=True, choices=list(KINDS))
        sp.add_argument("--by", default="Muse")
        sp.add_argument("--db", default=None)
        sp.add_argument("--writable", action="store_true")
        sp.add_argument("--timeout", type=int, default=None)
        sp.add_argument("--wait-timeout", type=int, default=1800)
        sp.add_argument("--source-id", default=None,
                        help="Q-01 pinning: origin identifier recorded in "
                             "context (default: the payload file's path)")
        sp.add_argument("--source-revision", default=None,
                        help="Q-01 pinning: source revision recorded in "
                             "context (default: git HEAD of the payload "
                             "file's tree, else 'unversioned')")
        sp.add_argument("file")
    wp = sub.add_parser("wait")
    wp.add_argument("job_id", type=int)
    wp.add_argument("--wait-timeout", type=int, default=1800)
    a = ap.parse_args()
    try:
        if a.cmd == "stage":
            code = sys.stdin.read() if a.file == "-" else Path(a.file).read_text()
            print(stage(a.kind, code, by=a.by, db=a.db, writable=a.writable,
                        timeout=a.timeout, source_id=a.source_id,
                        source_revision=a.source_revision, source_file=a.file))
            return 0
        if a.cmd == "wait":
            return _emit(wait(a.job_id, timeout_s=a.wait_timeout))
        code = sys.stdin.read() if a.file == "-" else Path(a.file).read_text()
        r = run(a.kind, code, by=a.by, db=a.db, writable=a.writable,
                timeout=a.timeout, wait_timeout=a.wait_timeout,
                source_id=a.source_id, source_revision=a.source_revision,
                source_file=a.file)
        print(f"[job {r['job_id']} {r['status']} exit_info={r['exit_info']}]", file=sys.stderr)
        return _emit(r)
    except TransportError as e:
        print(f"TRANSPORT_ERROR: {e}", file=sys.stderr)
        return 3
    except WaitTimeout as e:
        print(f"WAIT_TIMEOUT: job {e.job_id} still {e.status}", file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(main())
