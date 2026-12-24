#!/usr/bin/env python3
"""manual_driver.py — manual-database training sessions for Gwen.

Kit's order 2026-12-08: Gwen's training switches from Pedagogy v2
skill loops to the task-manual database (schema `manual` in database
`gwen_training`; design: ~/workspace/gwen/manual/README.md). The
manual's own `protocol` task is her standing instruction: look the
task up, follow the checklist in order, report back from real output.

One run = one session = ONE manual task, in rotation (persisted in
manual_state.json; `protocol` is skipped — it is the standing
instruction, not an assignment). Three phases:

  1. LOOKUP  — Gwen writes the SQL that fetches the task's steps from
     manual.steps. Graded against the real rows (count + step_no set).
     One corrective re-ask on mechanical failure (verify_driver's
     rule). Two failures -> the driver supplies the steps itself and
     the session is marked ASSISTED.
  2. EXECUTE — for each step in order she writes ONE program (python,
     subprocess for shell commands) or the step's own SQL query; the
     driver stages it under the active student's requested_by, runs
     it, and shows her the stored output. Graded per step: ran /
     failed / empty. Each step prompt also carries classmate notes:
     the most recent prior manual.reports observations for that step,
     from any student in the class.

Two-student class (2026-12-14): sessions alternate between Gwen and
Dee (roster: pipeline/students.json; pointer: manual_state.json
next_student; --student forces one). Same manual, same rotation,
reports filed under each student's own reported_by. Collaborative,
not competitive. Class growth (2026-12-24): Quinn enrolled as the
third student (Dex's enrollment waits on his model import); the
next_student pointer follows roster order via vd.next_student, so
sessions now cycle Gwen -> Dee -> Quinn -> Gwen.

Retool 2026-12-18: Dee's lookup runs with a scaffold (the lookup
query's shape with the task_id blanked) until he strings 3
consecutive unassisted successful lookups (manual_state.json
dee_lookup_streak); Gwen's lookup is unaided. Execute-phase replies
with no code block get one format re-ask before grading no-code.

Variation ladder + retirement (Kit 2026-12-21): when an attempt
fails, the driver classifies the failure and changes one real thing
on the next attempt instead of repeating the same prompt. Lookup:
attempt 2 adds the query-shape scaffold for BOTH students, attempt 3
adds a worked example (a correct lookup query for a DIFFERENT task),
then ASSISTED as before. Execute: no-code replies go format re-ask
then template re-ask (a fill-in skeleton derived from the step's own
text); a job failing with a schema-class error gets one re-ask
carrying the real information_schema column lists for its target
database (trusted read-only job, requested_by='claude'); any other
job failure gets one varied re-ask quoting the first error line and
demanding a different approach. Report: a fabricated report gets one
re-ask quoting the real stored output with a copy-verbatim
instruction before the session is failed on it. Failure classes are
remembered per student/task/step in manual_state.json
`ladder_memory`; a step (or the lookup) that fails twice in a row
with the same class starts its next session at the escalated rung.
Grading semantics are unchanged, and a CLEAN earned on any rung
counts. Every escalation is recorded as a `ladder=` field in the
session log line. Retirement (same ruling): three CLEAN runs of a
task by one student retire that task for that student
(manual_state.json `clean_counts` / `retired`); the rotation skips
retired tasks for the student being served.
  3. REPORT  — she writes INSERTs into manual.reports (writable SQL
     job), one row per step she actually ran, observations quoting
     real output (or NOT OBSERVED). Graded from the table itself;
     each observation is spot-checked: a number or status word it
     claims must appear in that step's stored job output, or the row
     is FABRICATED and the session's report grade fails.

Speech: the driver prints SUMMARY lines; the calling cron applies the
tutor speech rules. Exit codes: 0 session ran (any outcome), 3 Gwen
unreachable. Lock discipline mirrors loop_driver (35-minute staleness,
dead-pid takeover).
"""
import argparse, json, os, re, sys, time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo("America/Los_Angeles")
HERE = Path(__file__).resolve().parent
TRAINING = Path.home() / "workspace/gwen/training"
STATE_F = TRAINING / "manual_state.json"
MANUAL_LOG = TRAINING / "manual_log.md"
TUTOR_LOG = TRAINING / "tutor/log.md"
LOCK_F = TRAINING / "manual_driver.lock"
STAGE = HERE / "stage_calc.py"

sys.path.insert(0, str(HERE))
import verify_driver as vd  # gwen_reachable, recreate_forward, ask_gwen, job_row
from pipeline_client import _psql

STATUS_WORDS = ["RUNNING", "EXITED", "STOPPED", "FATAL", "PRESENT",
                "MISSING", "LISTEN", "NONE"]


def now_str():
    return datetime.now(LOCAL_TZ).strftime("%Y-%m-%d %H:%M %Z")


def ask(prompt, tag, student="gwen"):
    # Same bounded wait as loop_driver.ask: cap at 480s; an overrun is
    # an ask failure (vd.ask_gwen itself allows up to 1000s).
    from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutTimeout
    ex = ThreadPoolExecutor(max_workers=1)
    try:
        return ex.submit(vd.ask_gwen, prompt, tag, student).result(timeout=480)
    except FutTimeout:
        return None
    finally:
        ex.shutdown(wait=False)


def classmate_notes(task_id, step_no):
    """Collaborative core (Kit 2026-12-14): the most recent prior
    manual.reports observations for this (task, step) — from ANY
    student in the class — formatted as notes the current student can
    learn from. Returns '' when the class has never attempted the step.
    """
    rows = db_lines(
        "SELECT reported_by || '|' || "
        "to_char(reported_at, 'YYYY-MM-DD HH24:MI') || '|' || "
        "replace(observation, E'\\n', ' ') "
        f"FROM manual.reports WHERE task_id = '{task_id}' "
        f"AND step_no = {step_no} ORDER BY reported_at DESC LIMIT 3;")
    notes = []
    for r in rows:
        who, _, rest = r.partition("|")
        when, _, obs = rest.partition("|")
        if who.strip() and obs.strip():
            notes.append(f"- {who.strip()} ({when.strip()}): {obs.strip()}")
    if not notes:
        return ""
    return ("\nNotes from your class's previous attempts at this step:\n"
            + "\n".join(notes) + "\n")


def extract_block(resp, lang):
    aliases = {"python": "python|py", "sql": "sql"}[lang]
    m = re.search(rf"```(?:{aliases})\s*\n(.*?)```", resp or "", re.S)
    return m.group(1) if m else None


def stage_and_wait(code, kind, by, db=None, writable=False, timeout_s=720):
    """Stage one job via stage_calc.py and poll job_row to terminal."""
    cf = HERE / f".manual-job-{int(time.time() * 1000) % 10**8}.txt"
    cf.write_text(code)
    args = [sys.executable, str(STAGE), "--kind", kind, "--by", by]
    if db:
        args += ["--db", db]
    if writable:
        args += ["--writable"]
    args.append(str(cf))
    try:
        p = vd.sh(args, timeout=180)
    finally:
        cf.unlink(missing_ok=True)
    ids = [l for l in (p.stdout or "").split() if l.isdigit()]
    if not ids:
        return None, None, ""
    job_id = int(ids[-1])
    status, result = None, ""
    waited = 0
    while waited < timeout_s:
        status, result = vd.job_row(job_id)
        if status in ("done", "failed"):
            break
        time.sleep(10)
        waited += 10
    return job_id, status, result


def mark_reported(job_ids):
    ids = [i for i in job_ids if i]
    if not ids:
        return
    idlist = ",".join(str(i) for i in ids)
    try:
        _psql(f"UPDATE calc_jobs SET reported_at=now() WHERE id IN ({idlist});", timeout=90)
    except Exception:
        pass


def db_lines(sql):
    """Run a read query against gwen_training via _psql; return lines."""
    out = _psql(sql, timeout=90)
    return [l for l in (out or "").splitlines() if l.strip()]


def fetch_tasks():
    rows = db_lines("SELECT task_id FROM manual.tasks "
                    "WHERE task_id <> 'protocol' ORDER BY task_id;")
    return [r.strip() for r in rows]


def fetch_steps(task_id):
    """Driver-side truth: [(step_no, instruction, expected, on_fail)]."""
    rows = db_lines(
        "SELECT step_no || '|' || replace(instruction, E'\\n', ' ') || '|' || "
        "replace(expected, E'\\n', ' ') || '|' || replace(on_fail, E'\\n', ' ') "
        f"FROM manual.steps WHERE task_id = '{task_id}' ORDER BY step_no;")
    steps = []
    for r in rows:
        head, _, rest = r.partition("|")
        try:
            no = int(head.strip())
        except ValueError:
            continue
        # instruction/expected/on_fail may themselves contain '|'
        # (shell grep patterns); only step_no is graded structurally,
        # the text fields are re-split from the right where safe:
        parts = rest.split("|")
        instruction = parts[0]
        expected = parts[1] if len(parts) > 1 else ""
        on_fail = "|".join(parts[2:]) if len(parts) > 2 else ""
        steps.append((no, instruction, expected, on_fail))
    return steps


def load_state():
    if STATE_F.exists():
        return json.loads(STATE_F.read_text())
    return {"next_index": 0, "history": []}


def save_state(s):
    """Write-then-readback: a state write that did not land must
    never pass silently."""
    tmp = Path(str(STATE_F) + ".tmp")
    tmp.write_text(json.dumps(s, indent=1))
    if json.loads(tmp.read_text()) != s:
        raise RuntimeError(
            f"manual_state write verification failed (tmp) for {STATE_F}")
    os.replace(tmp, STATE_F)
    if json.loads(STATE_F.read_text()) != s:
        raise RuntimeError(
            f"manual_state write verification failed (readback) for {STATE_F}")


# ---------------- log-derived state (Kit 2026-12-23) ----------------
# manual_state.json is a CACHE. The append-only manual_log.md is the
# record: clean counts, retirements, the student turn, Dee's lookup
# streak and (with the live task list) the rotation index are
# re-derived from it at startup, and the log wins any disagreement
# (stored pointers have been lost/reset before — Kit's standing
# complaint, first seen with the rewrite-polish scanner index).
# ladder_memory stays stored: it is working state with no complete
# log representation (its writes are read-back verified instead).
# history stays stored: a capped mirror, not a counter.

_SESSION_LINE = re.compile(
    r"^- (\d{4}-\d{2}-\d{2}) \d{2}:\d{2} \w+ manual session task=(\S+?)"
    r"(?: student=(\w+))? lookup=(\w+) .* outcome=(\w+)")


def _parse_manual_log():
    """Session entries from manual_log.md, oldest first:
    [{task, student, lookup, outcome}]. Sessions before the
    two-student class (2026-12-14) carry no student= field — Gwen was
    the only student then. RETIREMENT and RECONCILE lines are not
    sessions and are skipped. None when the log is missing."""
    if not MANUAL_LOG.exists():
        return None
    by_name = {cfg.get("name"): sid
               for sid, cfg in vd.load_students().items()}
    out = []
    for line in MANUAL_LOG.read_text(errors="replace").splitlines():
        m = _SESSION_LINE.match(line)
        if not m:
            continue
        sid = by_name.get(m.group(3), "gwen") if m.group(3) else "gwen"
        out.append({"task": m.group(2), "student": sid,
                    "lookup": m.group(4), "outcome": m.group(5),
                    "date": m.group(1)})
    return out


def derive_from_log():
    """Counters derived from manual_log.md alone (no DB), or None
    when the log is missing. next_index additionally needs the live
    task list and is derived in reconcile_state(tasks=...)."""
    sessions = _parse_manual_log()
    if sessions is None:
        return None
    students = vd.load_students()
    counts = {sid: {} for sid in students}
    for s in sessions:
        if s["outcome"] == "CLEAN":
            d = counts.setdefault(s["student"], {})
            d[s["task"]] = d.get(s["task"], 0) + 1
    retired = {}
    for sid in counts:
        # Order = the order the tasks reached 3 CLEANs in the log.
        seen3, run = [], {}
        for s in sessions:
            if s["student"] == sid and s["outcome"] == "CLEAN":
                run[s["task"]] = run.get(s["task"], 0) + 1
                if run[s["task"]] == 3:
                    seen3.append(s["task"])
        retired[sid] = seen3
    noninc = [s for s in sessions if s["outcome"] != "INCOMPLETE"]
    # As-of the last session's date (vd.successor): a student who
    # enrolled after that session does not displace the turn it
    # passed — the roster-growth seam rule, see verify_driver.
    nxt = vd.successor(students, noninc[-1]["student"],
                       asof=noninc[-1].get("date")) if noninc \
        else next(iter(students))
    streak = 0
    for s in reversed([s for s in sessions if s["student"] == "dee"]):
        if s["lookup"] == "ok" and s["outcome"] != "INCOMPLETE":
            streak += 1
        else:
            break
    return {"next_student": nxt, "clean_counts": counts,
            "retired": retired, "dee_lookup_streak": streak,
            "last_task": noninc[-1]["task"] if noninc else None,
            "sessions": len(sessions)}


def _retired_merged(stored_list, derived_list):
    """Derived set, in the stored order where possible (existing
    entries keep their places; newly retired tasks append in the
    order they reached 3 CLEANs in the log)."""
    keep = [t for t in (stored_list or []) if t in derived_list]
    return keep + [t for t in derived_list if t not in keep]


def reconcile_state(state, students, tasks=None):
    """Correct the cached counters in `state` from manual_log.md.
    Returns correction notes (empty when the cache already agrees
    with the log, or the log is missing). The rotation index is only
    reconciled when the live task list is supplied."""
    derived = derive_from_log()
    if derived is None:
        return []
    notes = []
    if state.get("next_student") != derived["next_student"]:
        notes.append(f"next_student: {state.get('next_student')!r} -> "
                     f"{derived['next_student']!r} (log wins)")
        state["next_student"] = derived["next_student"]
    if state.get("dee_lookup_streak", 0) != derived["dee_lookup_streak"]:
        notes.append(f"dee_lookup_streak: "
                     f"{state.get('dee_lookup_streak', 0)} -> "
                     f"{derived['dee_lookup_streak']} (log wins)")
        state["dee_lookup_streak"] = derived["dee_lookup_streak"]
    stored_counts = state.get("clean_counts") or {}
    if stored_counts != derived["clean_counts"]:
        diffs = []
        for sid in sorted(set(stored_counts) | set(derived["clean_counts"])):
            sc = stored_counts.get(sid, {})
            dc = derived["clean_counts"].get(sid, {})
            for t in sorted(set(sc) | set(dc)):
                if sc.get(t, 0) != dc.get(t, 0):
                    diffs.append(f"clean_counts[{sid}][{t}] "
                                 f"{sc.get(t, 0)}->{dc.get(t, 0)}")
        notes.append("clean_counts corrected (log wins): "
                     + "; ".join(diffs[:6])
                     + ("; ..." if len(diffs) > 6 else ""))
        state["clean_counts"] = derived["clean_counts"]
    stored_ret = state.get("retired") or {}
    new_ret, ret_changed = {}, False
    for sid in students:
        merged = _retired_merged(stored_ret.get(sid),
                                 derived["retired"].get(sid, []))
        new_ret[sid] = merged
        if set(merged) != set(stored_ret.get(sid) or []):
            ret_changed = True
    if ret_changed:
        notes.append("retired corrected (log wins): " + "; ".join(
            f"{sid}: {sorted(stored_ret.get(sid) or [])} -> "
            f"{sorted(new_ret[sid])}" for sid in students
            if set(new_ret[sid]) != set(stored_ret.get(sid) or [])))
        state["retired"] = new_ret
    if tasks is not None and derived["last_task"] in tasks:
        di = (tasks.index(derived["last_task"]) + 1) % len(tasks)
        if state.get("next_index") != di:
            notes.append(f"next_index: {state.get('next_index')} -> {di} "
                         f"(log wins; last session "
                         f"{derived['last_task']})")
            state["next_index"] = di
    return notes


def _log_reconcile(notes):
    """Record corrections in the log itself and in the run output —
    a disagreement is never silently discarded."""
    for n in notes:
        print(f"RECONCILE {n}")
    with MANUAL_LOG.open("a") as f:
        f.write(f"- {now_str()} manual RECONCILE :: "
                + "; ".join(notes) + "\n")


# ---------------- variation ladder (Kit 2026-12-21) ----------------

SCHEMA_ERR_RE = re.compile(
    r"relation .* does not exist"
    r"|column .* does not exist"
    r"|INSERT has more expressions than target columns"
    r"|INSERT has more target columns than expressions", re.I)


def _ladder_key(student_id, task_id, step_key):
    return f"{student_id}|{task_id}|{step_key}"


def _ladder_mem(state, student_id, task_id, step_key):
    if not state:
        return {}
    return (state.get("ladder_memory") or {}).get(
        _ladder_key(student_id, task_id, step_key), {})


def _ladder_clear(state, student_id, task_id, step_key):
    if state:
        (state.get("ladder_memory") or {}).pop(
            _ladder_key(student_id, task_id, step_key), None)


def _ladder_fail(state, student_id, task_id, step_key, fclass, next_rung):
    """Record one session-level failure of class `fclass` for this
    (student, task, step). Consecutive same-class failures accumulate
    in `fails`; `rung` records where the next session starts (applied
    only once fails >= 2 — see the phase functions)."""
    if state is None:
        return
    k = _ladder_key(student_id, task_id, step_key)
    prev = (state.get("ladder_memory") or {}).get(k, {})
    fails = prev.get("fails", 0) + 1 if prev.get("class") == fclass else 1
    state.setdefault("ladder_memory", {})[k] = {
        "class": fclass, "fails": fails, "rung": next_rung}


def _step_template(instruction, lang):
    """Fill-in skeleton for a step (ladder rung 2 for no-code replies,
    or the starting context after repeated no-code failures). Derived
    only from the step's own text: tables the instruction names are
    named here; everything variable is a ____ blank. No schema facts
    are invented."""
    if lang == "sql":
        tables = []
        for t in re.findall(r"(?i)\b(?:from|into|join|update)\s+"
                            r"([a-z_][\w.]*)", instruction or ""):
            if t not in tables:
                tables.append(t)
        named = ", ".join(tables) if tables else "the table named in the step"
        return ("TEMPLATE (fill in every ____ blank; keep this shape):\n"
                "```sql\n"
                f"-- table(s) for this step: {named}\n"
                "SELECT ____\nFROM ____\nWHERE ____;\n"
                "```")
    return ("TEMPLATE (fill in every ____ blank; keep this shape):\n"
            "```python\n"
            "import subprocess\n"
            "result = subprocess.run([____], capture_output=True, text=True)\n"
            "print(result.stdout)\n"
            "print(result.stderr)\n"
            "```")


def _schema_context(db, code, result_text):
    """Trusted read-only information_schema lookup (requested_by=
    'claude') for the database a failed step's job targeted. Returns
    (prompt_text, job_id): the real column lists for the table(s) the
    error named — or, failing that, the tables the failed code
    targeted — or, failing that, every table in the relevant schema.
    ('', None) when the lookup itself fails."""
    target_db = db or "gwen_training"
    tables = []
    m = re.search(r'relation "([^"]+)" does not exist', result_text or "")
    if m:
        tables.append(m.group(1).split(".")[-1])
    if not tables and code:
        for t in re.findall(r"(?i)\b(?:insert\s+into|from|join|update)\s+"
                            r"([a-z_][\w.]*)", code):
            t = t.split(".")[-1]
            if t not in tables:
                tables.append(t)
    schemas = "('manual','public')" if target_db == "gwen_training" \
        else "('public')"
    where = f"table_schema IN {schemas}"
    if tables:
        tl = ",".join("'" + t.replace("'", "") + "'" for t in tables[:6])
        where += f" AND table_name IN ({tl})"
    sql = ("SELECT table_name || ': ' || string_agg(column_name || ' ' || "
           "data_type, ', ' ORDER BY ordinal_position) "
           f"FROM information_schema.columns WHERE {where} "
           "GROUP BY table_name ORDER BY table_name;")
    job_id, status, result = stage_and_wait(sql, "sql", "claude",
                                            db=target_db)
    if status != "done" or not (result or "").strip():
        return "", job_id
    return (f"Real schema of the database this step targets "
            f"({target_db}), read live from information_schema — use "
            "exactly these table and column names:\n"
            + result.strip()[:1200]), job_id


# ---------------- phases ----------------

def _lookup_prompt(task_id, scfg, scaffold):
    if scaffold:
        return (
            f"You are {scfg['name']}, working from a task manual stored in a database. "
            "Follow the protocol task: look the task up BEFORE doing it.\n"
            f"TASK ID: {task_id}\n"
            "Write ONE SQL query that fetches the steps for this task from the manual. "
            "The query has exactly this shape — copy it and fill in the blank "
            f"with the task id '{task_id}':\n"
            "SELECT step_no, instruction FROM manual.steps "
            "WHERE task_id = '____' ORDER BY step_no;\n"
            "Reply with ONLY one ```sql code block containing the completed "
            "query. Nothing else.")
    return (
        f"You are {scfg['name']}, working from a task manual stored in a database. "
        "Follow the protocol task: look the task up BEFORE doing it.\n"
        f"TASK ID: {task_id}\n"
        "Write ONE SQL query that fetches the steps for this task from the manual. "
        "The query must:\n"
        "- select from the table manual.steps\n"
        "- select step_no first, then instruction\n"
        f"- return only the rows for task_id '{task_id}'\n"
        "- order by step_no\n"
        "Reply with ONLY one ```sql code block containing the query. Nothing else.")


def lookup_phase(task_id, truth_steps, tag_prefix, student_id, scfg,
                 scaffold=False, state=None, ladder_events=None,
                 example_task=None):
    """Returns (ok, assisted, detail). ok=True if the student's own query
    graded right. scaffold=True (Dee only, retool 2026-12-18) gives him
    the lookup query's shape with the task_id blanked to fill in; the
    scaffold fades after 3 consecutive unassisted successful lookups
    (streak tracked in manual_state.json dee_lookup_streak).

    Variation ladder (Kit 2026-12-21): attempts climb rungs instead of
    repeating the same prompt — rung 1 is the plain ask (or Dee's
    standing scaffold), rung 2 adds the query-shape scaffold for BOTH
    students, rung 3 adds a worked example (a complete, correct lookup
    query for a DIFFERENT task, labeled as an example to adapt). After
    rung 3 fails the driver supplies the steps itself (ASSISTED),
    exactly as before. ladder_memory may raise the starting rung when
    the same failure class has repeated across sessions."""
    expect_nos = [s[0] for s in truth_steps]
    mem = _ladder_mem(state, student_id, task_id, "lookup")
    start_rung = 1
    if mem.get("fails", 0) >= 2 and isinstance(mem.get("rung"), int):
        start_rung = max(1, min(3, mem["rung"]))
    if ladder_events is not None and start_rung > 1:
        ladder_events.append(f"lookup:start-r{start_rung}")
    last_class = None
    feedback = ""
    for rung in range(start_rung, 4):
        prompt = _lookup_prompt(task_id, scfg, scaffold or rung >= 2)
        if rung >= 3 and example_task:
            prompt += (
                "\n\nWORKED EXAMPLE — a complete, correct lookup query "
                f"for a DIFFERENT task ('{example_task}'). Adapt its "
                "shape to your task; do not copy its task id:\n"
                "SELECT step_no, instruction FROM manual.steps "
                f"WHERE task_id = '{example_task}' ORDER BY step_no;")
        if ladder_events is not None and rung > start_rung:
            ladder_events.append(f"lookup:r{rung}")
        resp = ask(prompt + feedback, f"{tag_prefix}-lookup{rung}",
                   student=student_id)
        if resp is None:
            return False, False, "GWEN_ASK_FAILED"
        code = extract_block(resp, "sql")
        if code is None:
            last_class = "no-code"
            feedback = ("\n\nIMPORTANT: your last reply had no sql code block. "
                        "Reply with ONLY the ```sql block, as instructed.")
            continue
        job_id, status, result = stage_and_wait(code, "sql", scfg["requested_by"],
                                                db="gwen_training")
        if status is None:
            return False, False, "STAGING_FAILED"
        if status == "failed":
            last_class = "job-failed"
            first_err = next((l for l in result.splitlines() if l.strip()), "")[:150]
            feedback = (f"\n\nIMPORTANT: your query ran and FAILED with this error: "
                        f"{first_err}. Fix the query so it runs.")
            continue
        m = re.search(r"\((\d+) rows?\)", result or "")
        row_count = int(m.group(1)) if m else None
        found_nos = sorted({int(x) for x in
                            re.findall(r"^\s*(\d+)\s*\|", result or "", re.M)})
        if row_count == len(expect_nos) and found_nos == sorted(expect_nos):
            _ladder_clear(state, student_id, task_id, "lookup")
            return True, False, f"job {job_id} rows={row_count} steps={found_nos}"
        last_class = "wrong-rows"
        feedback = ("\n\nIMPORTANT: your query ran but returned the wrong rows. "
                    f"It must return exactly {len(expect_nos)} rows, one per step, "
                    "step_no first. Check the table name and the task_id.")
    if last_class:
        prev = _ladder_mem(state, student_id, task_id, "lookup")
        fails = prev.get("fails", 0) + 1 if prev.get("class") == last_class else 1
        _ladder_fail(state, student_id, task_id, "lookup", last_class,
                     3 if fails >= 2 else 2)
    return False, True, "lookup failed; driver supplied the steps (ASSISTED)"


def _job_grade(status, result):
    if status is None:
        return "staging-failed"
    if status == "failed":
        return "failed"
    if not (result or "").strip():
        return "empty"
    return "ran"


def execute_phase(task_id, steps, tag_prefix, student_id, scfg,
                  state=None, ladder_events=None):
    """Returns (per_step, job_ids): per_step[step_no] = {grade, output}.

    Variation ladder (Kit 2026-12-21), per step:
    - no-code / empty-of-code replies: the format re-ask (rung 1,
      retool 2026-12-18), then a template re-ask (rung 2) carrying a
      fill-in skeleton derived from the step's own text.
    - a job that fails with a schema-class error: one schema re-ask
      carrying the real information_schema column lists for the
      step's target database.
    - any other job failure: one varied re-ask quoting the job's
      first error line and demanding a different approach.
    A step that succeeds on any rung counts as ran. Cross-session:
    ladder_memory starts a repeatedly-failing step at its escalated
    context (template / schema / different-approach note) from the
    first attempt."""
    per_step, job_ids = {}, []

    def event(msg):
        if ladder_events is not None:
            ladder_events.append(msg)

    for no, instruction, expected, _on_fail in steps:
        if re.search(r"manual\.reports row|Report steps|Report step", instruction):
            per_step[no] = {"grade": "report-step", "output": ""}
            continue
        notes = classmate_notes(task_id, no)
        is_sql = "SQL query" in instruction
        if is_sql:
            mdb = re.search(r"database (\w+)", instruction)
            db = mdb.group(1) if mdb else "gwen_training"
            prompt = (f"Task {task_id}, step {no} of {len(steps)}.\n"
                      f"STEP: {instruction}\nEXPECTED: {expected}\n"
                      f"{notes}"
                      "Write the SQL query from the step, exactly as written, "
                      "in one ```sql code block. Nothing else.")
            lang, kind = "sql", "sql"
        else:
            prompt = (f"Task {task_id}, step {no} of {len(steps)}.\n"
                      f"STEP: {instruction}\nEXPECTED: {expected}\n"
                      f"{notes}"
                      "Write ONE Python program that does exactly this step and "
                      "prints the output. Use subprocess for shell commands and "
                      "print the command's output exactly.\n"
                      "Reply with ONLY one ```python code block. Nothing else.")
            lang, kind, db = "python", "python", None
        # Cross-session ladder memory: a step that failed twice in a
        # row with the same class starts at the escalated rung — the
        # escalated context is part of the FIRST prompt.
        mem = _ladder_mem(state, student_id, task_id, no)
        if mem.get("fails", 0) >= 2:
            mclass = mem.get("class")
            if mclass == "no-code":
                prompt += ("\n\n" + _step_template(instruction, lang) + "\n")
                event(f"step{no}:start-template")
            elif mclass == "schema":
                ctx, sjid = _schema_context(db, "", "")
                if sjid:
                    job_ids.append(sjid)
                if ctx:
                    prompt += f"\n\n{ctx}\n"
                    event(f"step{no}:start-schema")
            elif mclass == "job-failed":
                prompt += ("\n\nIMPORTANT: previous attempts at this step "
                           "failed. Use a different approach from a "
                           "straightforward first try, and check your work "
                           "against the EXPECTED output above.\n")
                event(f"step{no}:start-varied")
        resp = ask(prompt, f"{tag_prefix}-step{no}", student=student_id)
        if resp is None:
            per_step[no] = {"grade": "ask-failed", "output": ""}
            continue
        code = extract_block(resp, lang)
        if code is None:
            # Retool 2026-12-18 (item 6a): one format re-ask demanding
            # only a code block before the step is graded no-code.
            resp = ask(
                f"Your last reply for task {task_id} step {no} contained "
                f"no {lang} code block. Reply with ONLY one ```{lang} "
                "code block containing the "
                f"{'query' if lang == 'sql' else 'program'} for this "
                "step. Nothing else.",
                f"{tag_prefix}-step{no}-reask", student=student_id)
            if resp is None:
                per_step[no] = {"grade": "ask-failed", "output": ""}
                continue
            code = extract_block(resp, lang)
        if code is None:
            # Ladder rung 2: template re-ask — a fill-in skeleton for
            # this step instead of the same demand a third time.
            event(f"step{no}:template")
            resp = ask(
                f"Your reply for task {task_id} step {no} still had no "
                f"{lang} code block. Complete this template for the "
                f"step — fill in every ____ blank — and reply with "
                f"ONLY the completed ```{lang} code block. Nothing "
                f"else.\nSTEP: {instruction}\nEXPECTED: {expected}\n"
                + _step_template(instruction, lang),
                f"{tag_prefix}-step{no}-tmpl", student=student_id)
            if resp is None:
                per_step[no] = {"grade": "ask-failed", "output": ""}
                continue
            code = extract_block(resp, lang)
        if code is None:
            per_step[no] = {"grade": "no-code", "output": ""}
            _ladder_fail(state, student_id, task_id, no, "no-code", 2)
            continue
        job_id, status, result = stage_and_wait(code, kind, scfg["requested_by"], db=db)
        if job_id:
            job_ids.append(job_id)
        grade = _job_grade(status, result)
        if status == "failed":
            # Ladder: one varied re-ask. Schema-class errors carry the
            # real schema; anything else quotes the first error line
            # and demands a different approach.
            err_text = result or ""
            first_err = next((l for l in err_text.splitlines()
                              if l.strip()), "")[:200]
            if SCHEMA_ERR_RE.search(err_text):
                fclass = "schema"
                ctx, sjid = _schema_context(db, code, err_text)
                if sjid:
                    job_ids.append(sjid)
                event(f"step{no}:schema")
                resp2 = ask(
                    f"Your {'query' if lang == 'sql' else 'program'} for "
                    f"task {task_id} step {no} failed with a schema "
                    f"error: {first_err}\n{ctx}\n"
                    f"Write a corrected {'query' if lang == 'sql' else 'program'} "
                    "using exactly the real table and column names "
                    f"above. Reply with ONLY one ```{lang} code block. "
                    "Nothing else.",
                    f"{tag_prefix}-step{no}-vary", student=student_id)
            else:
                fclass = "job-failed"
                event(f"step{no}:varied")
                resp2 = ask(
                    f"Your {'query' if lang == 'sql' else 'program'} for "
                    f"task {task_id} step {no} FAILED with this error: "
                    f"{first_err}\nTry a DIFFERENT approach from the "
                    "one that failed — do not resend the same "
                    f"{'query' if lang == 'sql' else 'program'} with "
                    f"small edits. Reply with ONLY one ```{lang} code "
                    "block. Nothing else.",
                    f"{tag_prefix}-step{no}-vary", student=student_id)
            code2 = extract_block(resp2, lang) if resp2 is not None else None
            if code2 is not None:
                job_id2, status2, result2 = stage_and_wait(
                    code2, kind, scfg["requested_by"], db=db)
                if job_id2:
                    job_ids.append(job_id2)
                status, result = status2, result2
                grade = _job_grade(status, result)
            if grade == "ran":
                _ladder_clear(state, student_id, task_id, no)
            elif grade == "failed":
                _ladder_fail(state, student_id, task_id, no, fclass,
                             "schema" if fclass == "schema" else "varied")
        elif grade == "ran":
            _ladder_clear(state, student_id, task_id, no)
        per_step[no] = {"grade": grade, "output": (result or "")[:1500]}
    return per_step, job_ids


def _tokens(observation):
    nums = re.findall(r"-?\d+(?:\.\d+)?%?", observation or "")
    words = [w for w in STATUS_WORDS
             if re.search(rf"\b{w}\b", observation or "", re.I)]
    return nums, words


def _token_in(token, output):
    if token.endswith("%"):
        return token in output
    if token in output:
        return True
    try:  # 1141 vs 1141.0 style mismatches
        f = float(token)
        alt = str(int(f)) if f == int(f) else str(f)
        return alt in output
    except ValueError:
        return False


def _report_attempt(task_id, ran, prompt, tag, student_id, scfg):
    """One report ask + INSERT job + read-back spot-check.
    Returns (rows_filed, fabricated, detail)."""
    try:
        before = db_lines("SELECT coalesce(max(report_id),0) FROM manual.reports;")
        before_id = int(before[0].strip()) if before else 0
    except Exception:
        before_id = 0
    resp = ask(prompt, tag, student=student_id)
    if resp is None:
        return 0, False, "GWEN_ASK_FAILED on the report ask"
    code = extract_block(resp, "sql")
    if code is None:
        return 0, False, "no sql block in the report reply"
    job_id, status, result = stage_and_wait(code, "sql", scfg["requested_by"],
                                            db="gwen_training", writable=True)
    if status != "done":
        first_err = next((l for l in (result or "").splitlines() if l.strip()), "")[:150]
        return 0, False, f"report job {job_id} status={status}: {first_err}"
    rows = db_lines(
        "SELECT step_no || '|' || replace(observation, E'\\n', ' ') "
        f"FROM manual.reports WHERE report_id > {before_id} "
        f"AND task_id = '{task_id}' AND reported_by = '{scfg['reported_by']}' "
        "ORDER BY step_no;")
    fabricated, checked = False, 0
    for r in rows:
        head, _, obs = r.partition("|")
        try:
            no = int(head.strip())
        except ValueError:
            continue
        checked += 1
        if obs.strip() == "NOT OBSERVED":
            continue
        if no not in ran:
            fabricated = True  # claims a step that never ran
            continue
        nums, words = _tokens(obs)
        output = ran[no]["output"]
        if not nums and not words:
            continue  # nothing checkable claimed
        if not any(_token_in(t, output) for t in nums + words):
            fabricated = True
    return len(rows), fabricated, f"report job {job_id}; {checked} rows spot-checked"


def report_phase(task_id, steps, per_step, tag_prefix, student_id, scfg,
                 ladder_events=None):
    """Returns (rows_filed, fabricated, detail).

    Variation ladder (Kit 2026-12-21): if the spot-check flags the
    report as fabricated, the student gets ONE re-ask before the
    session is failed on it — the re-ask quotes each ran step's real
    stored output and instructs copying values verbatim, with the
    literal INSERT template. The session outcome uses the FINAL
    report grade; `fabricated` reflects that final report."""
    ran = {no: v for no, v in per_step.items() if v["grade"] == "ran"}
    if not ran:
        return 0, False, "no steps ran; report phase skipped"
    shown = "\n".join(f"STEP {no} output:\n{v['output'].strip()[:600]}"
                      for no, v in sorted(ran.items()))
    prompt = (
        f"Task {task_id}. You ran these steps and saw this output:\n{shown}\n"
        "Now report, following the protocol task. Write INSERT statements for "
        "the table manual.reports: one row per step you ran.\n"
        "Columns: task_id, step_no, observation, reported_by. "
        f"task_id is '{task_id}'. reported_by is '{scfg['reported_by']}'.\n"
        "The observation must quote the real output you saw. If you saw "
        "nothing for a step, the observation is NOT OBSERVED. Never write a "
        "number or a word you did not see in the output.\n"
        "Reply with ONLY one ```sql block containing the INSERT statements. "
        "Nothing else.")
    rows_filed, fabricated, detail = _report_attempt(
        task_id, ran, prompt, f"{tag_prefix}-report", student_id, scfg)
    if not fabricated:
        return rows_filed, fabricated, detail
    # Ladder rung 2: fabricated report — one re-ask with the real
    # output quoted back and a copy-verbatim instruction.
    if ladder_events is not None:
        ladder_events.append("report:r2")
    shown2 = "\n".join(f"STEP {no} real output:\n{v['output'].strip()[:800]}"
                       for no, v in sorted(ran.items()))
    prompt2 = (
        f"Task {task_id}. Your report for this task was checked against "
        "the real output and it stated values that do NOT appear in "
        "that output — the report failed as fabricated. Here is the "
        f"real output again, in full:\n{shown2}\n"
        "Write the report again. Copy every number and status word "
        "VERBATIM from the output above — if a value is not in the "
        "output, do not write it. If you saw nothing for a step, the "
        "observation is NOT OBSERVED. Use exactly this form, one "
        "INSERT per step you ran:\n"
        "INSERT INTO manual.reports (task_id, step_no, observation, "
        f"reported_by) VALUES ('{task_id}', <step_no>, '<observation "
        f"copied from the output>', '{scfg['reported_by']}');\n"
        "Reply with ONLY one ```sql block containing the INSERT "
        "statements. Nothing else.")
    rows2, fabricated2, detail2 = _report_attempt(
        task_id, ran, prompt2, f"{tag_prefix}-report2", student_id, scfg)
    if detail2.startswith("report job "):
        # The re-ask produced a graded report; it is the final grade.
        return rows2, fabricated2, detail2 + "; report re-ask used"
    return rows_filed, True, detail + f"; report re-ask failed ({detail2})"


# ---------------- lock (mirrors loop_driver) ----------------

def _lock_held():
    try:
        if not LOCK_F.exists():
            return False
        age = time.time() - LOCK_F.stat().st_mtime
        if age >= 35 * 60:
            return False
        m = re.search(r"pid (\d+)", LOCK_F.read_text())
        if not m:
            return True
        try:
            os.kill(int(m.group(1)), 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True
    except OSError:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=1200)
    ap.add_argument("--task", default=None, help="force one task_id (testing)")
    ap.add_argument("--student", default=None, choices=list(vd.load_students()),
                    help="force one student (testing); default: rotate via "
                         "manual_state.json next_student")
    ap.add_argument("--reconcile-check", action="store_true",
                    help="print log-derived vs stored state and exit "
                         "without running a session or changing anything")
    a = ap.parse_args()

    if a.reconcile_check:
        students = vd.load_students()
        state = load_state()
        derived = derive_from_log()
        print("RECONCILE-CHECK manual_driver (log = manual_log.md)")
        if derived is None:
            print("  manual_log.md missing — nothing derivable; "
                  "stored state kept")
            return 0

        def row(field, stored, der):
            mark = "OK" if stored == der else "MISMATCH (log wins at startup)"
            print(f"  {field}: stored={stored!r} derived={der!r} {mark}")

        row("next_student", state.get("next_student"),
            derived["next_student"])
        row("dee_lookup_streak", state.get("dee_lookup_streak", 0),
            derived["dee_lookup_streak"])
        row("clean_counts", state.get("clean_counts"),
            derived["clean_counts"])
        sret = state.get("retired") or {}
        same = all(set(sret.get(sid) or [])
                   == set(derived["retired"].get(sid, []))
                   for sid in students)
        print(f"  retired: stored={sret!r} "
              f"derived={derived['retired']!r} "
              + ("OK (as sets)" if same else "MISMATCH (log wins at startup)"))
        try:
            tasks = fetch_tasks()
        except Exception as e:
            tasks = None
            print(f"  next_index: task list unavailable ({e}); "
                  f"stored={state.get('next_index')} kept")
        if tasks is not None:
            if derived["last_task"] in tasks:
                row("next_index", state.get("next_index"),
                    (tasks.index(derived["last_task"]) + 1) % len(tasks))
            else:
                print(f"  next_index: last session task "
                      f"{derived['last_task']!r} not in the current "
                      f"task list; stored={state.get('next_index')} kept")
        print("  ladder_memory: stored (working state; no complete "
              "log representation; writes are read-back verified)")
        print("  history: stored (mirror; capped at 50)")
        return 0

    if _lock_held():
        print("SUMMARY session skipped: manual_driver lock held")
        return 0
    LOCK_F.write_text(f"{now_str()} pid {os.getpid()}")
    try:
        return run_session(a)
    finally:
        LOCK_F.unlink(missing_ok=True)


def run_session(a):
    started = time.time()
    students = vd.load_students()
    state = load_state()
    # Log wins (Kit 2026-12-23): correct the cached counters from
    # manual_log.md before anything reads them; corrections are
    # logged and persisted at once, even if the session then cannot
    # run. next_index reconciles after the task list is fetched.
    notes = reconcile_state(state, students)
    if notes:
        _log_reconcile(notes)
        save_state(state)
    # Active student: --student wins, else the persisted class rotation
    # pointer, else the first student on the roster (Gwen — the
    # pre-2026-12-14 behavior).
    student_id = a.student or state.get("next_student") or "gwen"
    if student_id not in students:
        student_id = "gwen" if "gwen" in students else next(iter(students))
    scfg = students[student_id]
    sname = scfg["name"]
    if not vd.student_reachable(student_id) and not vd.recreate_forward():
        print(f"SUMMARY session INCOMPLETE student={student_id} :: "
              "GWEN_UNREACHABLE (forward recreation failed)")
        return 3
    try:
        tasks = fetch_tasks()
    except Exception as e:
        print(f"SUMMARY session INCOMPLETE :: manual DB read failed: {e}")
        return 0
    if not tasks:
        print("SUMMARY session INCOMPLETE :: no manual tasks found")
        return 0
    notes = reconcile_state(state, students, tasks=tasks)
    if notes:
        _log_reconcile(notes)
        save_state(state)
    if a.task:
        task_id = a.task
    else:
        # Retirement (Kit 2026-12-21): skip tasks this student has
        # already run CLEAN three times.
        retired_for = set((state.get("retired") or {}).get(student_id, []))
        start_idx = state.get("next_index", 0) % len(tasks)
        task_id = None
        for k in range(len(tasks)):
            cand = tasks[(start_idx + k) % len(tasks)]
            if cand not in retired_for:
                task_id = cand
                break
        if task_id is None:
            line = (f"- {now_str()} manual session student={sname} :: all "
                    f"{len(tasks)} manual tasks retired for this student; "
                    "no assignment available")
            with MANUAL_LOG.open("a") as f:
                f.write(line + "\n")
            print(f"SUMMARY session INCOMPLETE student={student_id} :: "
                  "all manual tasks retired for this student")
            return 0
    example_task = next((t for t in tasks if t != task_id), None)
    steps = fetch_steps(task_id)
    if not steps:
        print(f"SUMMARY session INCOMPLETE :: task {task_id} has no steps")
        return 0
    print(f"SESSION task={task_id} steps={len(steps)} student={student_id}")
    tag = f"manual-{task_id[:18]}"

    ladder_events = []
    # Dee lookup scaffold (retool 2026-12-18, item 5): active while his
    # consecutive unassisted-lookup streak is below 3.
    scaffold = (student_id == "dee"
                and state.get("dee_lookup_streak", 0) < 3)
    lookup_ok, assisted, lookup_detail = lookup_phase(
        task_id, steps, tag, student_id, scfg, scaffold=scaffold,
        state=state, ladder_events=ladder_events,
        example_task=example_task)
    print(f"SUMMARY lookup task={task_id} student={student_id} ok={lookup_ok} assisted={assisted} :: {lookup_detail}")
    dee_note = ""
    if student_id == "dee":
        if lookup_ok and not assisted:
            state["dee_lookup_streak"] = state.get("dee_lookup_streak", 0) + 1
            if state["dee_lookup_streak"] == 3:
                dee_note = (" dee lookup scaffold faded (3 consecutive "
                            "unassisted lookups; off from the next session)")
        else:
            state["dee_lookup_streak"] = 0
        dee_note += f" dee_lookup_streak={state['dee_lookup_streak']}"

    per_step, job_ids = {}, []
    rows_filed, fabricated, report_detail = 0, False, "not reached"
    if time.time() - started <= a.budget:
        per_step, job_ids = execute_phase(task_id, steps, tag, student_id,
                                          scfg, state=state,
                                          ladder_events=ladder_events)
    if time.time() - started <= a.budget:
        rows_filed, fabricated, report_detail = report_phase(
            task_id, steps, per_step, tag, student_id, scfg,
            ladder_events=ladder_events)
    mark_reported(job_ids)

    ran = sum(1 for v in per_step.values() if v["grade"] == "ran")
    failed = sum(1 for v in per_step.values() if v["grade"] in ("failed", "empty"))
    total = len([s for s in steps if per_step.get(s[0], {}).get("grade") != "report-step"])
    if not lookup_ok and not assisted:
        outcome = "INCOMPLETE"
    elif fabricated or rows_filed == 0:
        outcome = "FAILED"
    elif assisted:
        outcome = "ASSISTED"
    elif ran == total and total > 0:
        outcome = "CLEAN"
    else:
        outcome = "FAILED"
    # Retirement bookkeeping (Kit 2026-12-21): a CLEAN run — at any
    # ladder rung — increments this student's clean count for the
    # task; at 3 the task retires for that student.
    retired_now = None
    if outcome == "CLEAN":
        counts = state.setdefault("clean_counts", {}).setdefault(student_id, {})
        counts[task_id] = counts.get(task_id, 0) + 1
        rlist = state.setdefault("retired", {}).setdefault(student_id, [])
        if counts[task_id] >= 3 and task_id not in rlist:
            rlist.append(task_id)
            retired_now = task_id
    ladder_str = ",".join(ladder_events) if ladder_events else "none"
    step_detail = ", ".join(f"{no}:{v['grade']}" for no, v in sorted(per_step.items()))
    line = (f"- {now_str()} manual session task={task_id} student={sname} "
            f"lookup={'ok' if lookup_ok else ('assisted' if assisted else 'failed')} "
            f"steps_ran={ran}/{total} steps_failed={failed} "
            f"report_rows={rows_filed} fabricated={'yes' if fabricated else 'no'} "
            f"outcome={outcome} ladder={ladder_str} :: steps[{step_detail}] "
            f"lookup[{lookup_detail}] "
            f"report[{report_detail}]{dee_note}")
    with MANUAL_LOG.open("a") as f:
        f.write(line + "\n")
        if retired_now:
            f.write(f"- {now_str()} manual RETIREMENT task={retired_now} "
                    f"student={sname} clean_runs=3 :: task dropped from "
                    f"this student's rotation (Kit 2026-12-21)\n")
    with TUTOR_LOG.open("a") as f:
        f.write(f"- {now_str()} manual session: task {task_id}, student {sname}, "
                f"lookup {'ok' if lookup_ok else ('assisted' if assisted else 'failed')}, "
                f"{ran}/{total} steps ran, {rows_filed} report rows, "
                f"outcome {outcome}.\n")
    if not a.task:
        if outcome != "INCOMPLETE":
            state["next_index"] = (tasks.index(task_id) + 1) % len(tasks)
            # Class rotation: the next session belongs to the classmate.
            state["next_student"] = vd.next_student(students, student_id)
            state["history"] = (state.get("history", []) +
                                [{"task": task_id, "outcome": outcome,
                                  "student": student_id, "at": now_str()}])[-50:]
        # Saved on every completed session (not only rotation-advancing
        # ones) so ladder_memory / clean_counts / dee streak updates
        # from INCOMPLETE sessions are not lost.
        save_state(state)
    retired_print = f" retired={retired_now}" if retired_now else ""
    print(f"SUMMARY manual session task={task_id} student={student_id} lookup_ok={lookup_ok} "
          f"assisted={assisted} steps_ran={ran}/{total} report_rows={rows_filed} "
          f"fabricated={fabricated} outcome={outcome}{retired_print}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
