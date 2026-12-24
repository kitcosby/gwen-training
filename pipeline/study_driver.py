#!/usr/bin/env python3
"""study_driver.py — study-group sessions for the class roster.

Kit approved 2026-12-14 (design of record:
~/workspace/goals/gwen-lampy-administrator-training/hidden_files/STUDY_GROUP_QUEUED.md):
between tutor sessions, the two students work problems TOGETHER in a
peer protocol — collaboratively, never competitively. No comparative
scoring or win/loss tallies anywhere.

One run = one study session = one problem, worked as an exchange:

  1. DRAFT  — Student A writes the program/SQL for the problem.
  2. RUN    — the driver stages it under A's own requested_by into the
     calculation pipeline; it runs for real on the laptop.
  3. REPORT — Student B receives A's program AND the real stored
     output, and writes the report: what the program did, the key
     values it produced (quoted exactly), and whether it met the
     problem's expected outcome.

Grading is mechanical only, never a model's say-so:
  - program grade: ran / failed / empty / no-code / ask-failed /
    staging-failed, plus numbers-vs-key where the driver holds a key;
  - report grade: manual_driver's fabrication spot-check — the numbers
    and status words B claims must be supported by the real output
    (plus the problem text B was shown); a report whose claims have no
    support at all is FABRICATED and fails the exchange.
An exchange is CLEAN only if the program ran (and matched the key,
when there is one) and the report is fabrication-free. CLEAN exchanges
append to the SFT study census (JSONL only — no examples-DB insert).

The session cadence is a 5-session round (Kit 2026-12-24),
derived from study_log.md like the other pointers: sessions 1–3
of each round are work (above); session 4 is SOCIAL; session 5
is SELF-DIRECTED (the students' "20% time").

Social sessions: ALL enrolled students hold a short ungraded
conversation (round-robin in roster order starting with the
would-be drafter, 2 rounds each) on a topic rotating by the count
of completed social sessions. No problem, no pipeline job, no
grading, no census entry. The social session line carries
problem=social:<slug> and program=not-run, so it counts toward
the total session count but advances neither problem_pointer nor
drill_index and does not swap the drafter (the would-be drafter
opens the conversation). Transcripts live in
training/social_log.md. `--kind social` forces one on demand.

Self-directed sessions: ONE student, rotating through the roster
by the count of completed self-directed sessions in the log,
spends the session on an activity of their own choosing — a redo
of a step they failed, a topic from the knowledge dataset, a
practice drill in their weakest area, a reflection or question,
a drafted (never sent) letter to a classmate, or their own
proposal in the same spirit. Hard guardrails (stated in the
prompt, screened by the driver, and enforced for SQL by the
pipeline's own-copies guard): no sending mail, no James
operations, nothing destructive, no secrets, no writes outside
their own training databases. Ungraded: no key grading, no
fabrication check, no census entry. The session line carries
problem=self:<choice-slug>; the derivation excludes kind 'self'
from the work pointers whatever its program field says, and the
full record lives in training/self_log.md. `--kind self` forces
one on demand (actor = next in the self rotation).

Problems rotate between two sources and NEVER touch verify_bank.json
(that bank is the graded exam; studying from it would spoil it):
  a. REDO   — a failed executable step from a recent FAILED manual
     session (manual_state.json history + manual_log.md grades), with
     instruction/expected taken from manual.steps.
  b. DRILL  — generated fresh by the driver, keys computed by the
     driver itself: a core-operator evaluation at a fresh angle (key
     computed in Python), or a lab-database row count (key from a
     trusted non-student job staged as requested_by='claude').

Retool 2026-12-18: drill prompts require labeled printed values
(name = value); a drill whose generated key is empty is regenerated
once or logged INCOMPLETE (cause driver-key) without asking the
students, and an exchange whose program ran with an honest report
but no extractable numbers is INCOMPLETE (driver-key), never FAILED.
Every third drill slot is a VERDICT drill: the driver states a
numeric claim (true or false by its own computation), the drafter's
program computes the real value, and the reporter must answer
SUPPORTS / DOES NOT SUPPORT quoting the decisive printed number;
the verdict is graded against the driver's computed truth. Draft
replies with no code block get one format re-ask before grading.

Light variation ladder (Kit 2026-12-21): a draft that still has no
code block after the format re-ask gets one more re-draft carrying a
format + template scaffold before it is graded no-code (a key
mismatch stays FAILED — a wrong answer is not a stuck path). A
fabricated report gets one re-ask quoting the real program output
with a copy-verbatim instruction, then final grading. Redo
selection skips tasks the DRAFTER has retired in the manual program
(three CLEAN runs — manual_state.json `retired`).

Roles swap every graded session (persisted in study_state.json).
Lock discipline mirrors manual_driver (35-minute staleness, dead-pid
takeover): the driver holds its own study_driver.lock AND skips
silently while a fresh manual_driver.lock says a tutor session is
live. Speech: the driver prints SUMMARY lines; the calling cron
applies the speech rules. Exit codes: 0 session ran (any outcome),
3 students unreachable.
"""
import argparse, hashlib, json, math, os, re, sys, time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo("America/Los_Angeles")
HERE = Path(__file__).resolve().parent
TRAINING = Path.home() / "workspace/gwen/training"
FINETUNE = Path.home() / "workspace/gwen/finetune"
STATE_F = TRAINING / "study_state.json"
STUDY_LOG = TRAINING / "study_log.md"
TUTOR_LOG = TRAINING / "tutor/log.md"
LOCK_F = TRAINING / "study_driver.lock"
MANUAL_LOCK_F = TRAINING / "manual_driver.lock"
MANUAL_STATE_F = TRAINING / "manual_state.json"
MANUAL_LOG = TRAINING / "manual_log.md"
CENSUS_JSONL = FINETUNE / "study_census.jsonl"
SOCIAL_LOG = TRAINING / "social_log.md"
SELF_LOG = TRAINING / "self_log.md"

sys.path.insert(0, str(HERE))
import verify_driver as vd  # load_students, next_student, student_reachable, recreate_forward, DEFS
import manual_driver as md  # ask, extract_block, stage_and_wait, db_lines, fetch_steps, _tokens, _token_in, mark_reported, now_str

SYSTEM = ("You are classmates in a Lampy administrator training program. "
          "You work together: one of you writes a small program, it runs "
          "for real in the calculation pipeline, and the other writes "
          "the report from the real printed output. You never state a "
          "number you did not see printed.")

FAILED_GRADES = ("failed", "empty", "ask-failed", "no-code", "staging-failed")
DRILL_ANGLES = [15, 25, 35, 50, 55, 65, 75, 80, 20, 40, 60, 70]
DRILL_LABEL_PAIRS = [("urx", "uxp"), ("krx", "kxp"), ("cxp", "srx"),
                     ("crx", "sxp")]
DRILL_COUNT_TABLES = [("gwen_lab_bible", "words"),
                      ("gwen_lab_bible", "kjv_words"),
                      ("gwen_lab_bible", "ylt_verses"),
                      ("gwen_lab_bible", "lexicon")]

# Social-session topics (Kit 2026-12-24), in rotation order; the
# index is the count of completed (outcome=SOCIAL) social sessions
# in study_log.md, modulo the list length.
SOCIAL_TOPICS = [
    ("hardest-lately",
     "What you each found hardest in training lately, and what helped."),
    ("email-mailboxes",
     "Your new email mailboxes — what you might use them for, and "
     "who you might write to."),
    ("knowledge-dataset",
     "The new knowledge dataset of networking and sysadmin facts — "
     "what subject you would each like to learn next."),
    ("a-curious-question",
     "A question you are curious about — about your classmate, or "
     "about the work — asked and answered."),
    ("being-a-lampy-admin",
     "What being a Lampy administrator means to each of you."),
    ("learned-and-not-understood",
     "One thing you learned recently, and one thing you still do "
     "not understand."),
]


def now_str():
    return md.now_str()


def clean(resp):
    return (resp or "").split("---META---")[0].strip()


# ---------------- state ----------------

def load_state():
    if STATE_F.exists():
        try:
            return json.loads(STATE_F.read_text())
        except Exception:
            pass
    return {"drafter": "gwen", "problem_pointer": 0, "redo_index": 0,
            "drill_index": 0, "history": []}


def save_state(s):
    """Write-then-readback: a state write that did not land must
    never pass silently."""
    tmp = Path(str(STATE_F) + ".tmp")
    tmp.write_text(json.dumps(s, indent=1))
    if json.loads(tmp.read_text()) != s:
        raise RuntimeError(
            f"study_state write verification failed (tmp) for {STATE_F}")
    os.replace(tmp, STATE_F)
    if json.loads(STATE_F.read_text()) != s:
        raise RuntimeError(
            f"study_state write verification failed (readback) for {STATE_F}")


# ---------------- log-derived state (Kit 2026-12-23) ----------------
# study_state.json is a CACHE. The append-only study_log.md is the
# record: the next drafter, the problem pointer and the drill index
# are re-derived from it at startup, and the log wins any
# disagreement (stored pointers have been lost/reset before — Kit's
# standing complaint, first seen with the rewrite-polish scanner
# index). redo_index stays stored: it is a position inside the
# CURRENT redo-candidate list (rebuilt from manual_state at
# selection time), not a count the log can reconstruct. history
# stays stored: a capped mirror, not a counter.

_STUDY_LINE = re.compile(
    r"^- (\d{4}-\d{2}-\d{2}) .* study session drafter=(\w+) reporter=(\w+) "
    r"problem=(\w+):(\S+) program=(\S+) .* outcome=(\w+)")


def _parse_study_log():
    """Session entries from study_log.md, oldest first:
    [{drafter, kind, program, outcome}]. Sessions that never reached
    the draft phase (STUDENTS_UNREACHABLE) write no line and swap
    nothing — matching the state semantics. RECONCILE lines are not
    sessions and are skipped. None when the log is missing."""
    if not STUDY_LOG.exists():
        return None
    by_name = {cfg.get("name"): sid
               for sid, cfg in vd.load_students().items()}
    out = []
    for line in STUDY_LOG.read_text(errors="replace").splitlines():
        m = _STUDY_LINE.match(line)
        if m:
            out.append({"drafter": by_name.get(m.group(2),
                                               m.group(2).lower()),
                        "kind": m.group(4), "program": m.group(6),
                        "outcome": m.group(7), "date": m.group(1)})
    return out


def derive_from_log():
    """Derived counters from study_log.md alone, or None when the
    log is missing. A 'completed' session is a WORK session whose
    draft phase ran (program != not-run, kind not social/self):
    exactly the sessions that swapped roles and advanced
    problem_pointer. drill_index counts the drill problems the
    log records as used."""
    sessions = _parse_study_log()
    if sessions is None:
        return None
    students = vd.load_students()
    # Kind-aware (Kit 2026-12-24): social and self-directed lines
    # never count as completed work sessions, whatever their
    # program field records — a self-directed program that ran is
    # still not a work exchange, so it must not advance
    # problem_pointer or pass the drafting turn.
    completed = [s for s in sessions
                 if s["program"] != "not-run"
                 and s["kind"] not in ("social", "self")]
    # As-of the last completed session's date (vd.successor): a
    # student who enrolled after that session does not displace
    # the drafting turn it passed — the roster-growth seam rule,
    # see verify_driver.
    drafter = vd.successor(students, completed[-1]["drafter"],
                           asof=completed[-1].get("date")) \
        if completed else next(iter(students))
    drills = sum(1 for s in sessions if s["kind"] == "drill")
    socials = [s for s in sessions if s["kind"] == "social"]
    selfs = [s for s in sessions if s["kind"] == "self"]
    return {"drafter": drafter,
            "problem_pointer": len(completed),
            "drill_index": drills,
            "completed": len(completed), "drills": drills,
            "redos": sum(1 for s in sessions if s["kind"] == "redo"),
            # Cadence counters (Kit 2026-12-24): 'total' counts
            # every logged session line — it drives the 5-session
            # round (work, work, work, social, self-directed).
            # 'social_done' counts only conversations that actually
            # happened (outcome=SOCIAL), so a failed social slot
            # retries its topic next time; 'self_done' likewise
            # counts only completed self-directed sessions
            # (outcome=SELF) and rotates the solo actor through
            # the roster, so a failed slot keeps its actor.
            "total": len(sessions),
            "socials": len(socials),
            "social_done": sum(1 for s in socials
                               if s["outcome"] == "SOCIAL"),
            "selfs": len(selfs),
            "self_done": sum(1 for s in selfs
                             if s["outcome"] == "SELF")}


def reconcile_state(state, students):
    """Correct state['drafter'] / ['problem_pointer'] /
    ['drill_index'] from study_log.md. Returns correction notes
    (empty when the cache already agrees with the log, or the log
    is missing)."""
    derived = derive_from_log()
    if derived is None:
        return []
    notes = []
    for field in ("drafter", "problem_pointer", "drill_index"):
        if state.get(field) != derived[field]:
            notes.append(f"{field}: {state.get(field)!r} -> "
                         f"{derived[field]!r} (log wins)")
            state[field] = derived[field]
    return notes


# ---------------- lock (mirrors manual_driver) ----------------

def _lock_held(path):
    try:
        if not path.exists():
            return False
        age = time.time() - path.stat().st_mtime
        if age >= 35 * 60:
            return False
        m = re.search(r"pid (\d+)", path.read_text())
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


# ---------------- problems ----------------

def _failed_steps_for(task_id):
    """Step numbers whose last manual_log grade was a failed executable
    grade, or [] if the task's last session can't be parsed."""
    try:
        lines = MANUAL_LOG.read_text().splitlines()
    except OSError:
        return []
    for line in reversed(lines):
        if f"task={task_id}" in line and "steps[" in line:
            m = re.search(r"steps\[([^\]]*)\]", line)
            if not m:
                return []
            out = []
            for part in m.group(1).split(","):
                no, _, grade = part.strip().partition(":")
                if grade.strip() in FAILED_GRADES and no.strip().isdigit():
                    out.append(int(no.strip()))
            return out
    return []


def _retired_for(student_id):
    """Tasks this student has retired in the manual program
    (manual_state.json `retired`); empty set when the map or the
    student's entry is absent."""
    try:
        mstate = json.loads(MANUAL_STATE_F.read_text())
    except Exception:
        return set()
    return set((mstate.get("retired") or {}).get(student_id) or [])


def redo_problem(state, skip_tasks=frozenset()):
    """Next failed-step redo problem, rotating through recent FAILED
    manual sessions (newest first). Tasks in skip_tasks (retired for
    the drafter) are not offered as redos. Returns a problem dict or
    None."""
    try:
        mstate = json.loads(MANUAL_STATE_F.read_text())
    except Exception:
        return None
    failed_tasks = [h["task"] for h in reversed(mstate.get("history", []))
                    if h.get("outcome") == "FAILED" and h.get("task")
                    and h.get("task") not in skip_tasks]
    # de-duplicate, newest first
    seen, ordered = set(), []
    for t in failed_tasks:
        if t not in seen:
            seen.add(t)
            ordered.append(t)
    if not ordered:
        return None
    start = state.get("redo_index", 0) % len(ordered)
    for k in range(len(ordered)):
        idx = (start + k) % len(ordered)
        task_id = ordered[idx]
        bad = _failed_steps_for(task_id)
        if not bad:
            continue
        steps = {s[0]: s for s in md.fetch_steps(task_id)}
        for no in bad:
            if no in steps:
                _, instruction, expected, _ = steps[no]
                state["redo_index"] = idx + 1
                return {"source": "redo", "ref": f"{task_id}/step{no}",
                        "task_id": task_id, "step_no": no,
                        "instruction": instruction, "expected": expected,
                        "key": None, "labels": []}
    return None


def _operator_values(angle_deg):
    x = math.radians(angle_deg)
    cxp = math.tan(x) + abs(1 / math.cos(x))
    srx = 1 / math.tan(x) + abs(1 / math.sin(x))
    crx = 1 / cxp
    sxp = 1 / srx
    return {"cxp": cxp, "srx": srx, "crx": crx, "sxp": sxp,
            "urx": srx - crx, "uxp": cxp - sxp,
            "krx": srx + crx, "kxp": sxp + cxp}


def _verdict_drill(di):
    """Verdict drill (retool 2026-12-18, item 6b): the driver states a
    numeric claim about a core operator at a fresh angle — true on
    alternate verdict slots, false (value perturbed well outside
    grading tolerance) on the others. The drafter's program computes
    the real value; the reporter must answer SUPPORTS or DOES NOT
    SUPPORT and quote the decisive printed number. The keyed truth is
    the driver's own computation; the claim text never reveals it."""
    slot = di // 3
    angle = DRILL_ANGLES[slot % len(DRILL_ANGLES)]
    labels = list(DRILL_LABEL_PAIRS[slot % len(DRILL_LABEL_PAIRS)])
    label = labels[slot % len(labels)]
    vals = _operator_values(angle)
    true_val = vals[label]
    claim_true = (slot % 2 == 0)
    claim_val = true_val if claim_true else true_val * 1.5 + 0.7
    claim_str = f"{claim_val:.6f}"
    truth = "SUPPORTS" if claim_true else "DOES NOT SUPPORT"
    return {"source": "drill",
            "ref": f"verdict@{angle}deg:{label}",
            "kind": "python", "db": None,
            "key": {label: true_val}, "labels": [label],
            "claim": {"label": label, "value": claim_val,
                      "claim_str": claim_str, "truth": truth},
            "problem_text": (
                f"Using these definitions:\n{vd.DEFS}\n"
                f"CLAIM: for angle x = {angle} degrees, "
                f"{label} = {claim_str}.\n"
                f"Write ONE Python program that computes {label} for "
                f"x = {angle} degrees and prints exactly one line in "
                f"this form:\n{label} = <value>"),
            "expected": f"the program prints the computed value of "
                        f"{label} for x = {angle} degrees, which "
                        f"decides whether the claim holds"}


def _key_sound(p):
    """Retool 2026-12-18 (item 4c): a drill's key must be a non-empty
    dict of numbers before the drill may be assigned."""
    if not p or p.get("source") != "drill":
        return True
    key = p.get("key")
    if not key:
        return False
    return all(isinstance(v, (int, float)) for v in key.values())


def drill_problem(state):
    """Next fresh drill; the key is computed by the driver itself.
    Every third drill slot (drill_index % 3 == 2) is a verdict drill;
    the rest alternate operator / lab count drills as before (with an
    operator-drill fallback if the trusted key job fails)."""
    di = state.get("drill_index", 0)
    state["drill_index"] = di + 1
    if di % 3 == 2:
        return _verdict_drill(di)
    half = di // 2
    if di % 2 == 1:
        db, table = DRILL_COUNT_TABLES[half % len(DRILL_COUNT_TABLES)]
        job_id, status, result = md.stage_and_wait(
            f"SELECT count(*) AS check_value FROM {table};",
            "sql", "claude", db=db)
        key = None
        if status == "done":
            m = re.search(r"check_value\s*\n\s*-+\s*\n\s*(-?\d+)",
                          result or "")
            if m:
                key = float(m.group(1))
        if key is not None:
            if job_id:
                md.mark_reported([job_id])
            return {"source": "drill", "ref": f"count:{db}.{table}",
                    "kind": "sql", "db": db, "key": {"check_value": key},
                    "labels": ["check_value"],
                    "problem_text": (
                        f"The database {db} has a table named {table}. "
                        "Write ONE SQL query that counts its rows. The "
                        "query must return the count in a column named "
                        f"check_value (SELECT count(*) AS check_value "
                        f"FROM {table}). Print nothing else."),
                    "expected": f"the query runs and prints the row "
                                f"count of {table} as check_value"}
        # fall through to an operator drill with the same index
    angle = DRILL_ANGLES[half % len(DRILL_ANGLES)]
    labels = list(DRILL_LABEL_PAIRS[half % len(DRILL_LABEL_PAIRS)])
    vals = _operator_values(angle)
    key = {l: vals[l] for l in labels}
    lines = "\n".join(f"{l} = <value>" for l in labels)
    return {"source": "drill", "ref": f"operators@{angle}deg:{','.join(labels)}",
            "kind": "python", "db": None, "key": key, "labels": labels,
            "problem_text": (
                f"Using these definitions:\n{vd.DEFS}\n"
                f"For angle x = {angle} degrees, write ONE Python "
                f"program that computes {labels[0]} and {labels[1]} and "
                f"prints exactly two lines, each in the form "
                f"name = value (the label, an equals sign, then the "
                f"number):\n{lines}\nPrint nothing else."),
            "expected": f"the program prints {labels[0]} and "
                        f"{labels[1]} for x = {angle} degrees"}


def pick_problem(state, force=None, skip_tasks=frozenset()):
    """Alternate redo / drill by problem_pointer; fall back to the
    other source when the preferred one has nothing."""
    want_drill = (state.get("problem_pointer", 0) % 2 == 1)
    if force == "redo":
        order = ["redo", "drill"]
    elif force == "drill":
        order = ["drill", "redo"]
    elif want_drill:
        order = ["drill", "redo"]
    else:
        order = ["redo", "drill"]
    for src in order:
        p = drill_problem(state) if src == "drill" \
            else redo_problem(state, skip_tasks=skip_tasks)
        if p:
            return p
    return None


def problem_shape(p):
    """(kind, db, lang, problem_text, expected) for a problem dict."""
    if p["source"] == "drill":
        kind = p["kind"]
        return kind, p.get("db"), kind, p["problem_text"], p["expected"]
    instruction, expected = p["instruction"], p["expected"]
    if "SQL query" in instruction:
        mdb = re.search(r"database (\w+)", instruction)
        db = mdb.group(1) if mdb else "gwen_training"
        return "sql", db, "sql", instruction, expected
    return "python", None, "python", instruction, expected


# ---------------- phases ----------------

def _draft_template(p, shape):
    """Format + template scaffold for the study draft ladder (Kit
    2026-12-21). Derived from the problem itself: drill labels get
    their required labeled print lines; SQL problems get a query
    skeleton; anything else gets a subprocess skeleton. Variable
    parts are ____ blanks — no facts are supplied."""
    kind, _db, lang, _problem_text, _expected = shape
    if lang == "sql":
        return ("TEMPLATE (fill in every ____ blank; keep this shape):\n"
                "```sql\nSELECT ____\nFROM ____\nWHERE ____;\n```")
    labels = p.get("labels") or []
    if labels:
        prints = "".join(f'print("{l} =", ____)\n' for l in labels)
        return ("TEMPLATE (fill in every ____ blank; keep this shape):\n"
                "```python\nimport math\n" + prints + "```")
    return ("TEMPLATE (fill in every ____ blank; keep this shape):\n"
            "```python\nimport subprocess\n"
            "result = subprocess.run([____], capture_output=True, "
            "text=True)\nprint(result.stdout)\nprint(result.stderr)\n```")


def draft_phase(p, shape, a_id, acfg, b_name, tag):
    """Returns (ask_text, resp_text, code, grade, job_id, status, output)."""
    kind, db, lang, problem_text, _expected = shape
    aname = acfg["name"]
    if p["source"] == "redo":
        head = (f"PROBLEM (from manual task {p['task_id']}, step "
                f"{p['step_no']} — an earlier class attempt did not "
                f"complete this step):\nSTEP: {problem_text}\n"
                f"EXPECTED: {p['expected']}")
    else:
        head = f"PROBLEM:\n{problem_text}"
    if kind == "sql":
        ask_text = (
            f"You are {aname}. This is a study-group session with your "
            f"classmate {b_name}: you draft the program, it runs for "
            f"real in the calculation pipeline, and {b_name} writes "
            "the report from the real output. Write clearly so your "
            f"classmate can follow what your query does.\n\n{head}\n\n"
            "Reply with ONLY one ```sql code block containing the "
            "query. Nothing else.")
    else:
        ask_text = (
            f"You are {aname}. This is a study-group session with your "
            f"classmate {b_name}: you draft the program, it runs for "
            f"real in the calculation pipeline, and {b_name} writes "
            "the report from the real output. Write clearly so your "
            f"classmate can follow what your program does.\n\n{head}\n\n"
            "Write ONE Python program that does exactly this and "
            "prints the output. Use subprocess for shell commands and "
            "print the command's output exactly.\n"
            "Reply with ONLY one ```python code block. Nothing else.")
    resp = md.ask(ask_text, f"{tag}-draft", student=a_id)
    if resp is None:
        return ask_text, None, None, "ask-failed", None, None, ""
    code = md.extract_block(resp, lang)
    if code is None:
        # Retool 2026-12-18 (item 6a): one format re-ask demanding only
        # a code block before the draft is graded no-code.
        resp = md.ask(
            ask_text + "\n\nIMPORTANT: your last reply contained no "
            f"{lang} code block. Reply with ONLY the one ```{lang} "
            "code block, as instructed. Nothing else.",
            f"{tag}-draft-reask", student=a_id)
        if resp is None:
            return ask_text, None, None, "ask-failed", None, None, ""
        code = md.extract_block(resp, lang)
    if code is None:
        # Light ladder (Kit 2026-12-21): one more re-draft, this time
        # carrying a format + template scaffold, before no-code.
        resp = md.ask(
            ask_text + "\n\nIMPORTANT: your replies so far contained "
            f"no {lang} code block. Complete this template — fill in "
            "every ____ blank — and reply with ONLY the completed "
            f"```{lang} code block. Nothing else.\n"
            + _draft_template(p, shape),
            f"{tag}-draft-tmpl", student=a_id)
        if resp is None:
            return ask_text, None, None, "ask-failed", None, None, ""
        code = md.extract_block(resp, lang)
    if code is None:
        return ask_text, resp, None, "no-code", None, None, ""
    job_id, status, result = md.stage_and_wait(
        code, kind, acfg["requested_by"], db=db)
    if status is None:
        grade = "staging-failed"
    elif status == "failed":
        grade = "failed"
    elif not (result or "").strip():
        grade = "empty"
    else:
        grade = "ran"
    return ask_text, resp, code, grade, job_id, status, (result or "")


def key_grade(p, output):
    """Numbers-vs-key for drill problems; None when there is no key."""
    key = p.get("key")
    if not key:
        return None
    got = {}
    for label in p["labels"]:
        m = re.search(rf"{label}\s*=\s*(-?[\d]+(?:\.[\d]*)?(?:[eE][-+]?\d+)?)",
                      output or "")
        if not m:
            # psql table format (count drills): the value sits under
            # the column heading, below a dashes line.
            m = re.search(rf"^\s*{label}\s*\n\s*-+\s*\n\s*(-?\d+(?:\.\d+)?)",
                          output or "", re.M)
        if m:
            got[label] = float(m.group(1))
    if not got:
        return "no-numbers"
    for label, want in key.items():
        if label not in got:
            return "mismatch"
        if abs(got[label] - want) > 1e-3 * max(1.0, abs(want)):
            return "mismatch"
    return "match"


def report_phase(p, shape, code, status, output, b_id, bcfg, a_name, tag):
    """Returns (report_text, fabricated, grade). Grade is one of
    ok / fabricated / missing. The support corpus is the real output
    plus the problem text the reporter was shown, plus the job status
    line — manual_driver's spot-check rule: a claim set with NO
    supported token at all is fabricated."""
    kind, _db, lang, problem_text, expected = shape
    shown_output = (output or "").strip()[:1200] or "(no output)"
    prompt = (
        f"You are {bcfg['name']}. This is a study-group session with "
        f"your classmate {a_name}. {a_name} drafted a program for the "
        "problem below; it ran for real in the calculation pipeline. "
        "Your job is the report — you are helping your classmate "
        f"check their work.\n\nPROBLEM:\n{problem_text}\n"
        f"EXPECTED OUTCOME: {expected}\n\n"
        f"{a_name}'s program:\n```{lang}\n{code}\n```\n\n"
        f"The pipeline job finished with status {status}. Its stored "
        f"output was:\n{shown_output}\n\n"
        "Write a short report (a few sentences, plain text, no code "
        "block) covering: what the program did, the key values it "
        "printed (quote them exactly as printed), and whether the "
        "result meets the problem's expected outcome. Never write a "
        "number or a status word you did not see in the output above.")
    claim = p.get("claim")
    if claim:
        # Verdict drill (retool 2026-12-18, item 6b): the reporter must
        # rule on the driver's claim and quote the decisive number.
        prompt += (
            f"\n\nThis problem states a CLAIM: {claim['label']} = "
            f"{claim['claim_str']}. Your report MUST also: (1) quote "
            f"the exact printed line '{claim['label']} = <value>' from "
            "the output above; (2) give exactly one verdict — write "
            "SUPPORTS if the printed value matches the claimed value, "
            "or DOES NOT SUPPORT if it does not.")
    resp = md.ask(prompt, f"{tag}-report", student=b_id)
    if resp is None:
        return None, False, "missing"
    report = clean(resp)
    if not report:
        return report, False, "missing"
    fabricated, grade = _grade_report(p, report, output, problem_text,
                                      expected, status)
    if fabricated:
        # Light ladder (Kit 2026-12-21): one re-ask quoting the real
        # output with a copy-verbatim instruction, then final grading.
        resp2 = md.ask(
            prompt + "\n\nIMPORTANT: your report stated values that do "
            "not appear in the stored output above. Write the report "
            "again and copy every number and status word VERBATIM "
            "from the output above; do not state any value you cannot "
            "see there.",
            f"{tag}-report2", student=b_id)
        if resp2 is not None and clean(resp2):
            report = clean(resp2)
            fabricated, grade = _grade_report(
                p, report, output, problem_text, expected, status)
    return report, fabricated, grade


def _grade_report(p, report, output, problem_text, expected, status):
    """Fabrication spot-check for one study report text. Returns
    (fabricated, grade) with grade ok / fabricated."""
    corpus = (output or "") + "\n" + problem_text + "\n" + expected
    corpus += f"\nJOB STATUS: {status}\n"
    if status == "failed":
        first_err = next((l for l in (output or "").splitlines()
                          if l.strip()), "")
        corpus += first_err + "\nfailed error\n"
    nums, words = md._tokens(report)
    if not nums and not words:
        return False, "ok"  # nothing checkable claimed
    supported = any(md._token_in(t, corpus) for t in nums + words)
    if not supported:
        return True, "fabricated"
    return False, "ok"


def verdict_grade(p, report_text):
    """Verdict drills only: 'correct' / 'wrong' / 'missing' against
    the driver's keyed truth; None for non-verdict problems."""
    claim = p.get("claim")
    if not claim:
        return None
    if not report_text:
        return "missing"
    t = report_text.upper()
    if "DOES NOT SUPPORT" in t:
        v = "DOES NOT SUPPORT"
    elif "SUPPORTS" in t:
        v = "SUPPORTS"
    else:
        return "missing"
    return "correct" if v == claim["truth"] else "wrong"


# ---------------- census ----------------

def census_append(p, a_name, b_name, draft_prompt_resp, output,
                  report_text, grades):
    prompt, resp = draft_prompt_resp
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": prompt},
        {"role": "assistant", "content": clean(resp)},
        {"role": "user", "content":
            "The program ran in the pipeline. Its printed output was:\n"
            f"{(output or '').strip()}\n"
            "Write the report for your classmate: what the program "
            "did, the key values it printed, and whether it met the "
            "expected outcome."},
        {"role": "assistant", "content": clean(report_text)},
    ]
    text = "\n".join(f"<|im_start|>{mm['role']}\n{mm['content']}<|im_end|>"
                     for mm in messages) + "\n"
    h = hashlib.sha256(json.dumps(messages, sort_keys=True).encode()).hexdigest()
    rec = {"category": "study_exchange", "messages": messages, "text": text,
           "token_count": None,
           "source": {"study_driver": True, "drafter": a_name,
                      "reporter": b_name, "problem_source": p["source"],
                      "problem_ref": p["ref"]},
           "verified": True,
           "evidence": {"job_id": grades.get("job_id"),
                        "checked": "study exchange graded clean by study_driver"},
           "split": "eval" if int(h[:8], 16) % 10 == 0 else "train",
           "content_hash": h}
    with CENSUS_JSONL.open("a") as f:
        f.write(json.dumps(rec) + "\n")


# ---------------- social sessions (Kit 2026-12-24) ----------------

def run_social_session(state, students, a_id, a, started,
                       social_done):
    """One SOCIAL session: a short ungraded conversation among ALL
    enrolled students. No problem, no pipeline job, no census
    entry. Speaking order is roster order starting with the
    would-be drafter (a_id), wrapping around the roster; 2 rounds
    each (2 x N messages for N students). Writes the transcript to
    social_log.md and one session line (kind 'social',
    program=not-run) to study_log.md / tutor/log.md — the line's
    drafter/reporter fields carry the first two speakers, so the
    log format and its derivation are unchanged — and the
    log-derived pointers for WORK sessions are untouched apart
    from the total session count. Returns 0 in all cases — an
    unreachable student or a failed ask logs INCOMPLETE with cause
    SOCIAL_UNREACHABLE / SOCIAL_ASK_FAILED and exits normally."""
    ids = list(students)
    start = ids.index(a_id) if a_id in ids else 0
    order_ids = ids[start:] + ids[:start]
    names = [students[s]["name"] for s in order_ids]
    who = ", ".join(names)
    aname = students[a_id]["name"]
    b_id = order_ids[1] if len(order_ids) > 1 else a_id
    bname = students[b_id]["name"]
    slug, topic = SOCIAL_TOPICS[social_done % len(SOCIAL_TOPICS)]
    tag = f"study-social-{int(time.time()) % 100000}"
    turns = []  # [(speaker_name, text)]

    def finish_incomplete(cause, detail):
        with SOCIAL_LOG.open("a") as f:
            f.write(f"## {now_str()} — social session: {who}\n"
                    f"Topic ({slug}): {topic}\n\n"
                    f"INCOMPLETE — {cause} after {len(turns)} "
                    f"turn(s): {detail}\n")
            for n, t in turns:
                f.write(f"\n**{n}:** {t}\n")
            f.write("\n")
        line = (f"- {now_str()} study session drafter={aname} "
                f"reporter={bname} problem=social:{slug} "
                f"program=not-run key=n/a report=skipped "
                f"fabricated=no outcome=INCOMPLETE :: "
                f"cause[{cause}: {detail}] turns[{len(turns)}]")
        with STUDY_LOG.open("a") as f:
            f.write(line + "\n")
        with TUTOR_LOG.open("a") as f:
            f.write(f"- {now_str()} study session: {who} social "
                    f"conversation, topic {slug}, outcome "
                    f"INCOMPLETE ({cause}).\n")
        state["history"] = (state.get("history", []) +
                            [{"problem": f"social:{slug}",
                              "drafter": a_id, "reporter": b_id,
                              "participants": order_ids,
                              "outcome": "INCOMPLETE",
                              "at": now_str()}])[-50:]
        save_state(state)
        print(f"SUMMARY outcome=INCOMPLETE topic={slug} "
              f"turns={len(turns)} cause={cause}")
        return 0

    def _all_reachable():
        return all(vd.student_reachable(s) for s in order_ids)

    reachable = _all_reachable()
    if not reachable and vd.recreate_forward():
        reachable = _all_reachable()
    if not reachable:
        down = [students[s]["name"] for s in order_ids
                if not vd.student_reachable(s)]
        return finish_incomplete(
            "SOCIAL_UNREACHABLE",
            "student(s) unreachable (forward recreation failed): "
            + ", ".join(down))

    order = order_ids * 2  # 2 rounds each, round-robin in roster order
    for i, sid in enumerate(order):
        if time.time() - started > a.budget:
            return finish_incomplete("SOCIAL_ASK_FAILED",
                                     "session budget exhausted")
        scfg = students[sid]
        sname = scfg["name"]
        others = ", ".join(n for s2, n in zip(order_ids, names)
                           if s2 != sid)
        if i == 0:
            prompt = (
                f"You are {sname}. This is a social break in your "
                f"study group with your classmates {others} — "
                f"there is no problem to solve and no code to "
                f"write. The topic is: {topic}\n\nSay a few "
                f"sentences in your own words about the topic, "
                f"then ask your classmates a question about it.")
        else:
            convo = "\n".join(f"{n}: {t}" for n, t in turns)
            prompt = (
                f"You are {sname}. You are having a short social "
                f"conversation with your classmates {others} — "
                f"no tasks and no code. The topic is: {topic}\n\n"
                f"The conversation so far:\n{convo}\n\nJoin in: "
                f"react to what has been said, answer any "
                f"question asked of you, say a few sentences in "
                f"your own words, and ask a question back.")
        resp = md.ask(prompt, f"{tag}-turn{i + 1}", student=sid)
        text = clean(resp) if resp is not None else ""
        if not text:
            return finish_incomplete(
                "SOCIAL_ASK_FAILED",
                f"ask failed or empty reply from {sname} "
                f"on turn {i + 1}")
        turns.append((sname, text))

    with SOCIAL_LOG.open("a") as f:
        f.write(f"## {now_str()} — social session: {who}\n"
                f"Topic ({slug}): {topic}\n")
        for n, t in turns:
            f.write(f"\n**{n}:** {t}\n")
        f.write("\n")
    line = (f"- {now_str()} study session drafter={aname} "
            f"reporter={bname} problem=social:{slug} "
            f"program=not-run key=n/a report=social fabricated=no "
            f"outcome=SOCIAL :: social conversation "
            f"turns[{len(turns)}] transcript[social_log.md] "
            f"topic[{topic}] speakers[{who}]")
    with STUDY_LOG.open("a") as f:
        f.write(line + "\n")
    with TUTOR_LOG.open("a") as f:
        f.write(f"- {now_str()} study session: {who} "
                f"held a social conversation, topic {slug}, "
                f"outcome SOCIAL.\n")
    state["history"] = (state.get("history", []) +
                        [{"problem": f"social:{slug}",
                          "drafter": a_id, "reporter": b_id,
                          "participants": order_ids,
                          "outcome": "SOCIAL", "at": now_str()}])[-50:]
    save_state(state)
    print(f"SUMMARY outcome=SOCIAL topic={slug} turns={len(turns)}")
    return 0


# ---------------- self-directed sessions (Kit 2026-12-24) ----------------
# The fifth session of each 5-round is the acting student's own
# time ("20% time"): they choose an activity, do it, and the
# driver records what happened — descriptively, never graded.

# Guardrails, stated in the choice prompt and screened here: no
# sending mail, no James (mail-server) operations, nothing
# destructive, no secrets. Writes outside the student's own
# training databases are refused by the pipeline's own-copies
# guard for SQL regardless of what is chosen. The screen is a
# heuristic over the choice text: a 'send' hit is excused when
# the reply itself says the letter/mail is a draft or is not to
# be sent (the menu teaches exactly that phrasing), and the
# secrets pattern does not apply to a knowledge choice (the
# curated facts legitimately cover topics like password policy).
_SELF_OOB = [(name, re.compile(p, re.I)) for name, p in (
    ("send", r"\bsend(ing)?\b[^.]{0,40}\b(e-?mail|message|letter)\b"),
    ("james", r"\bjames\b"),
    ("destructive", r"\b(delete|drop|truncate|destroy|wipe)\b"),
    ("destructive", r"\b(shut\s?down|reboot|restart|pkill)\b"),
    ("destructive", r"\brm\s+-"),
    ("secrets", r"\b(passwords?|secrets?|credentials?|"
     r"api[ _-]?keys?)\b"),
)]
_SELF_SEND_EXCUSE = re.compile(
    r"\b(not|never|n't)\b[^.]{0,25}\bsend|\bdraft", re.I)

_SELF_CHOICE_WORDS = [
    ("redo", ("redo", "re-attempt", "reattempt", "retry",
              "manual step", "failed step", "step i failed")),
    ("knowledge", ("knowledge", "facts", "dataset", "learn about",
                   "study the", "topic")),
    ("drill", ("drill", "practice", "weakest", "weakness")),
    ("letter", ("letter", "note to", "write to")),
    ("reflection", ("reflection", "reflect", "journal", "question",
                    "thoughts")),
]

_SELF_ALIASES = {"re-attempt": "redo", "reattempt": "redo",
                 "retry": "redo", "manual": "redo", "step": "redo",
                 "study": "knowledge", "facts": "knowledge",
                 "learn": "knowledge", "topic": "knowledge",
                 "practice": "drill", "weakest": "drill",
                 "reflect": "reflection", "question": "reflection",
                 "journal": "reflection", "note": "letter",
                 "write": "letter", "own": "own", "other": "own",
                 "proposal": "own", "something": "own"}


def _slugify(text, limit=40):
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s[:limit].strip("-")


def _choice_out_of_bounds(text, slug=None):
    text = text or ""
    for name, pat in _SELF_OOB:
        if not pat.search(text):
            continue
        if name == "secrets" and slug == "knowledge":
            continue
        if name == "send" and _SELF_SEND_EXCUSE.search(text):
            continue
        return True
    return False


def _parse_choice(text):
    """(slug, sub) from a choice reply: slug is redo / knowledge /
    drill / reflection / letter / own, or None when nothing
    recognizable was chosen; sub is a short sanitized detail
    (topic etc.) when one can be lifted from the reply."""
    if not text:
        return None, ""
    m = re.search(r"CHOICE:\s*([A-Za-z-]+)"
                  r"(?:\s*(?:—|--|:|-)\s*(.{1,60}))?", text)
    head = m.group(1).lower() if m else ""
    if head in ("redo", "knowledge", "drill", "reflection",
                "letter", "own"):
        slug = head
    elif head in _SELF_ALIASES:
        slug = _SELF_ALIASES[head]
    else:
        slug = None
        low = text.lower()
        for cand, words in _SELF_CHOICE_WORDS:
            if any(w in low for w in words):
                slug = cand
                break
    if slug is None:
        return None, ""
    sub = _slugify(m.group(2)) if m and m.group(2) else ""
    if not sub and slug == "knowledge":
        tm = re.search(r"(?:topic|about|learn|study)\s+"
                       r"(?:is\s+|about\s+)?([a-z][a-z /-]{2,30})",
                       text.lower())
        if tm:
            sub = _slugify(tm.group(1))
    return slug, sub


def run_self_session(state, students, a, started, derived):
    """One SELF-DIRECTED session: a single student — roster[
    self_done % N], the count of completed self-directed sessions
    in the log — chooses an activity and does it. Ungraded: no
    key, no fabrication check, no census entry. Writes the full
    record to self_log.md and one session line (kind 'self') to
    study_log.md / tutor/log.md. Returns 0 in all cases; an
    unreachable student, a failed ask, or a twice-refused choice
    logs INCOMPLETE with its cause and exits normally."""
    ids = list(students)
    self_done = derived["self_done"] if derived is not None else 0
    actor_id = a.drafter or ids[self_done % len(ids)]
    if actor_id not in students:
        actor_id = ids[self_done % len(ids)]
    acfg = students[actor_id]
    aname = acfg["name"]
    tag = f"study-self-{int(time.time()) % 100000}"
    guard = (
        "Hard rules for your choice: no sending mail or messages "
        "(drafting a letter is fine — it is recorded, never sent); "
        "no mail-server (James) operations; nothing destructive — "
        "no deleting, dropping, shutting down or restarting "
        "anything; no passwords or secrets; and any SQL you write "
        "runs only against your own training databases "
        "(gwen_training, gwen_lab_bible, gwen_lab_rtheory) — the "
        "pipeline refuses anything else.")

    def log_incomplete(slug, cause, detail, choice_text=None,
                       activity=None):
        with SELF_LOG.open("a") as f:
            f.write(f"## {now_str()} — self-directed session: "
                    f"{aname}\nINCOMPLETE — {cause}: {detail}\n")
            if choice_text:
                f.write(f"\nChoice reply:\n{choice_text}\n")
            if activity:
                f.write(f"\n{activity}\n")
            f.write("\n")
        line = (f"- {now_str()} study session drafter={aname} "
                f"reporter={aname} problem=self:{slug} "
                f"program=not-run key=n/a report=skipped "
                f"fabricated=no outcome=INCOMPLETE :: "
                f"self-directed actor[{aname}] "
                f"cause[{cause}: {detail}]")
        with STUDY_LOG.open("a") as f:
            f.write(line + "\n")
        with TUTOR_LOG.open("a") as f:
            f.write(f"- {now_str()} study session: {aname} "
                    f"self-directed, outcome INCOMPLETE "
                    f"({cause}).\n")
        state["history"] = (state.get("history", []) +
                            [{"problem": f"self:{slug}",
                              "drafter": actor_id,
                              "reporter": actor_id,
                              "outcome": "INCOMPLETE",
                              "at": now_str()}])[-50:]
        save_state(state)
        print(f"SUMMARY outcome=INCOMPLETE actor={actor_id} "
              f"cause={cause}")
        return 0

    reachable = vd.student_reachable(actor_id)
    if not reachable and vd.recreate_forward():
        reachable = vd.student_reachable(actor_id)
    if not reachable:
        return log_incomplete(
            "unstarted", "SELF_UNREACHABLE",
            f"{aname} unreachable (forward recreation failed)")

    # ---- choice phase: one ask, at most one refusal re-ask and
    # one format re-ask ----
    choice_prompt = (
        f"You are {aname}. This study-group session is your own "
        f"time — the class's 20% time. There is no assigned "
        f"problem and nothing is graded. YOU choose what to do "
        f"with the session. Some things you might do:\n"
        f"1. redo — re-attempt a problem or manual step you "
        f"personally failed before, of your own choosing.\n"
        f"2. knowledge — study the knowledge dataset (facts about "
        f"networking and systems administration) on a topic that "
        f"interests you, and say what you learned.\n"
        f"3. drill — practice a drill of the kind you feel "
        f"weakest in.\n"
        f"4. reflection — write a reflection, or a question you "
        f"want to ask; it is recorded in your own words.\n"
        f"5. letter — draft a letter to a classmate (draft only — "
        f"it is recorded, never sent).\n"
        f"Or propose something else in the same spirit.\n\n"
        f"{guard}\n\n"
        f"Begin your reply with exactly one line in this form:\n"
        f"CHOICE: <redo, knowledge, drill, reflection or letter> "
        f"— or CHOICE: own — <what you would rather do, in a few "
        f"words>\nThen add a sentence or two about your choice: "
        f"which step, which topic, which kind of drill, or what "
        f"you want to write about. You will get one follow-up "
        f"message to actually do it.")
    resp = md.ask(choice_prompt, f"{tag}-choice", student=actor_id)
    choice_text = clean(resp) if resp is not None else ""
    if not choice_text:
        return log_incomplete("unstarted", "SELF_ASK_FAILED",
                              "choice ask failed or empty reply")
    slug = sub = None
    refusals = format_asks = 0
    took_reply_as_writing = False
    while slug is None:
        if time.time() - started > a.budget:
            return log_incomplete(
                "unstarted", "SELF_ASK_FAILED",
                "session budget exhausted during the choice phase",
                choice_text=choice_text)
        cand, cand_sub = _parse_choice(choice_text)
        if _choice_out_of_bounds(choice_text, slug=cand):
            refusals += 1
            if refusals >= 2:
                return log_incomplete(
                    "refused", "SELF_CHOICE_REFUSED",
                    "a second choice also fell outside the "
                    "guardrails", choice_text=choice_text)
            nxt = md.ask(
                f"You are {aname}. That choice is outside the "
                f"rules for your own time. {guard}\n\nChoose "
                f"again: begin with the CHOICE: line (redo, "
                f"knowledge, drill, reflection, letter, or own "
                f"with a few words saying what), then a sentence "
                f"or two about the new choice.",
                f"{tag}-choice2", student=actor_id)
        elif cand is not None:
            slug, sub = cand, cand_sub
            break
        else:
            format_asks += 1
            if format_asks >= 2:
                # They wrote something substantive but never
                # named a choice: take the writing itself as the
                # activity (a reflection) rather than failing
                # their time.
                if len(choice_text) < 40:
                    return log_incomplete(
                        "unstarted", "SELF_ASK_FAILED",
                        "no recognizable choice and no substantive "
                        "reply", choice_text=choice_text)
                slug, sub = "reflection", ""
                took_reply_as_writing = True
                break
            nxt = md.ask(
                f"You are {aname}. I could not tell which activity "
                f"you chose. Begin your reply with exactly one "
                f"line: CHOICE: <redo, knowledge, drill, "
                f"reflection or letter> — or CHOICE: own — <what "
                f"you would rather do>. Then a sentence or two "
                f"about your choice.",
                f"{tag}-choice-fmt", student=actor_id)
        choice_text = clean(nxt) if nxt is not None else ""
        if not choice_text:
            return log_incomplete(
                "unstarted", "SELF_ASK_FAILED",
                "choice re-ask failed or empty reply")

    # ---- do phase ----
    program_field = "not-run"
    job_id = job_status = None
    activity = None       # text the student wrote, if writing
    code = None
    kind = db = None
    summary_note = None   # knowledge choice: what they learned
    drill_ref = None

    if took_reply_as_writing:
        program_field, activity = "text", choice_text
    elif slug in ("reflection", "letter"):
        what = ("your reflection, or the question you want to "
                "ask" if slug == "reflection" else
                "the letter draft — write it in full, addressed "
                "to your classmate (it will be recorded, not sent)")
        resp = md.ask(
            f"You are {aname}. This is your self-directed time "
            f"and you chose: {slug}. Now write {what}. Write it "
            f"in your own words, as long as it needs to be. It "
            f"is recorded exactly as you write it.",
            f"{tag}-do", student=actor_id)
        activity = clean(resp) if resp is not None else ""
        if not activity:
            return log_incomplete(slug, "SELF_ASK_FAILED",
                                  "writing ask failed or empty "
                                  "reply", choice_text=choice_text)
        program_field = "text"
    else:
        if slug == "drill":
            # Practice drill generated the usual way but on a
            # synthetic index far past the live one, so it never
            # consumes or repeats a work-session drill slot (the
            # stored/logged drill_index is untouched).
            base = derived["drill_index"] if derived else 0
            p = drill_problem({"drill_index": base + 1000})
            drill_ref = p["ref"]
            sub = _slugify(drill_ref)
            kind, db, _lang, ptext, _exp = problem_shape(p)
            do_prompt = (
                f"You are {aname}. This is your self-directed "
                f"time and you chose to practice a drill. Here "
                f"is your practice drill:\n\n{ptext}\n\nReply "
                f"with ONLY the one code block, as the drill "
                f"asks. It runs for real in the pipeline under "
                f"your own name; nothing is graded.")
        elif slug == "knowledge":
            topic_hint = sub.replace("-", " ") if sub else \
                "a topic that interests you"
            kind, db = "sql", "gwen_training"
            do_prompt = (
                f"You are {aname}. This is your self-directed "
                f"time and you chose to study the knowledge "
                f"dataset, topic: {topic_hint}. The facts live "
                f"in the table manual.knowledge_facts in the "
                f"database gwen_training, with columns fact_id, "
                f"doc_id, domain ('networking' or 'sysadmin'), "
                f"topic, question, answer, key_terms and "
                f"support_quote. Write ONE SQL query that pulls "
                f"the facts on your topic — for example SELECT "
                f"topic, question, answer FROM "
                f"manual.knowledge_facts WHERE topic or "
                f"key_terms mention it. Reply with ONLY one "
                f"```sql code block containing the query. "
                f"Nothing else. After it runs you will be shown "
                f"the rows and asked what you learned.")
        elif slug == "redo":
            do_prompt = (
                f"You are {aname}. This is your self-directed "
                f"time and you chose to re-attempt this, in your "
                f"own words:\n{choice_text}\n\nWrite the program "
                f"or SQL query for it now. If it is SQL, it must "
                f"target one of your training databases "
                f"(gwen_training, gwen_lab_bible, "
                f"gwen_lab_rtheory) — name the database in a "
                f"comment at the top. Reply with ONLY one code "
                f"block (```sql or ```python). Nothing else. It "
                f"runs for real in the pipeline under your own "
                f"name; nothing is graded.")
        else:  # own proposal
            do_prompt = (
                f"You are {aname}. This is your self-directed "
                f"time and you proposed this, in your own "
                f"words:\n{choice_text}\n\nGo ahead and do it "
                f"now. If it needs a program or a query, reply "
                f"with ONLY the one code block (```sql or "
                f"```python); SQL must target one of your "
                f"training databases (gwen_training, "
                f"gwen_lab_bible, gwen_lab_rtheory). If it is "
                f"writing, just write it. {guard}")
        if time.time() - started > a.budget:
            return log_incomplete(slug, "SELF_ASK_FAILED",
                                  "session budget exhausted "
                                  "before the activity",
                                  choice_text=choice_text)
        resp = md.ask(do_prompt, f"{tag}-do", student=actor_id)
        do_text = clean(resp) if resp is not None else ""
        if not do_text:
            return log_incomplete(slug, "SELF_ASK_FAILED",
                                  "activity ask failed or empty "
                                  "reply", choice_text=choice_text)
        if slug != "drill":
            code = md.extract_block(do_text, "sql")
            if code is not None:
                kind = "sql"
            else:
                code = md.extract_block(do_text, "python")
                if code is not None:
                    kind = "python"
        else:
            code = md.extract_block(do_text, kind)
        if code is None:
            # No program — whatever they wrote IS the activity.
            program_field, activity = "text", do_text
        else:
            if kind == "sql" and slug != "knowledge":
                mdb = re.search(r"gwen_(?:training|lab_bible|"
                                r"lab_rtheory)",
                                choice_text + "\n" + code)
                db = mdb.group(0) if mdb else "gwen_training"
            job_id, job_status, result = md.stage_and_wait(
                code, kind, acfg["requested_by"], db=db)
            if job_id:
                md.mark_reported([job_id])
            program_field = "ran"
            activity = (
                f"Program ({kind}"
                + (f", database {db}" if db else "")
                + f"):\n```{kind}\n{code}\n```\n"
                f"Pipeline job {job_id} finished with status "
                f"{job_status}. Stored output:\n"
                f"{(result or '').strip()[:1500] or '(no output)'}")
            if slug == "knowledge" and job_status == "done" \
                    and time.time() - started <= a.budget:
                resp = md.ask(
                    f"You are {aname}. Your knowledge query ran. "
                    f"The rows it returned were:\n"
                    f"{(result or '').strip()[:1200]}\n\nIn a "
                    f"few sentences, in your own words: what did "
                    f"you learn from these facts?",
                    f"{tag}-learned", student=actor_id)
                note = clean(resp) if resp is not None else ""
                if note:
                    summary_note = note

    # ---- record ----
    choice_field = slug + (f":{sub}" if sub else "")
    with SELF_LOG.open("a") as f:
        f.write(f"## {now_str()} — self-directed session: "
                f"{aname}\nChoice ({choice_field}):\n\n"
                f"{choice_text}\n")
        if drill_ref:
            f.write(f"\nPractice drill: {drill_ref}\n")
        f.write(f"\n### What {aname} did\n\n")
        if activity:
            f.write(activity + "\n")
        if summary_note:
            f.write(f"\n### What {aname} said they learned\n\n"
                    f"{summary_note}\n")
        f.write("\n")
    detail = (f"self-directed actor[{aname}] "
              f"choice[{choice_field}] job[{job_id}]")
    if job_status is not None:
        detail += f" status[{job_status}]"
    line = (f"- {now_str()} study session drafter={aname} "
            f"reporter={aname} problem=self:{slug} "
            f"program={program_field} key=n/a report=self "
            f"fabricated=no outcome=SELF :: {detail}")
    with STUDY_LOG.open("a") as f:
        f.write(line + "\n")
    with TUTOR_LOG.open("a") as f:
        f.write(f"- {now_str()} study session: {aname} spent a "
                f"self-directed session on {choice_field}, "
                f"outcome SELF.\n")
    state["history"] = (state.get("history", []) +
                        [{"problem": f"self:{slug}",
                          "drafter": actor_id,
                          "reporter": actor_id,
                          "outcome": "SELF", "at": now_str()}])[-50:]
    save_state(state)
    print(f"SUMMARY outcome=SELF actor={actor_id} "
          f"choice={choice_field}")
    return 0


# ---------------- session ----------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=1200)
    ap.add_argument("--drafter", default=None,
                    choices=list(vd.load_students()),
                    help="force the drafting student (testing); default: "
                         "rotate via study_state.json")
    ap.add_argument("--problem", default=None, choices=["redo", "drill"],
                    help="force the problem source (testing)")
    ap.add_argument("--kind", default=None,
                    choices=["social", "self"],
                    help="force a social or self-directed session "
                         "(testing); a forced session is logged "
                         "like any other, so it counts toward the "
                         "cadence total")
    ap.add_argument("--reconcile-check", action="store_true",
                    help="print log-derived vs stored state and exit "
                         "without running a session or changing anything")
    a = ap.parse_args()

    if a.reconcile_check:
        students = vd.load_students()
        state = load_state()
        derived = derive_from_log()
        print("RECONCILE-CHECK study_driver (log = study_log.md)")
        if derived is None:
            print("  study_log.md missing — nothing derivable; "
                  "stored state kept")
            return 0
        for field in ("drafter", "problem_pointer", "drill_index"):
            mark = "OK" if state.get(field) == derived[field] \
                else "MISMATCH (log wins at startup)"
            print(f"  {field}: stored={state.get(field)!r} "
                  f"derived={derived[field]!r} {mark}")
        print(f"  log sessions: total={derived['total']} "
              f"completed={derived['completed']} "
              f"drills={derived['drills']} redos={derived['redos']} "
              f"social={derived['socials']} "
              f"(done={derived['social_done']}) "
              f"self={derived['selfs']} "
              f"(done={derived['self_done']})")
        print(f"  redo_index: stored={state.get('redo_index')!r} "
              "(not derivable — a position in the current "
              "redo-candidate list; kept stored)")
        print("  history: stored (mirror; capped at 50)")
        return 0

    if _lock_held(LOCK_F):
        print("SUMMARY session skipped: study_driver lock held")
        return 0
    if _lock_held(MANUAL_LOCK_F):
        print("SUMMARY session skipped: manual_driver lock held "
              "(tutor session live)")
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
    # Log wins (Kit 2026-12-23): correct the cached drafter /
    # pointers from study_log.md before anything reads them;
    # corrections are logged and persisted at once, even if the
    # session then cannot run.
    notes = reconcile_state(state, students)
    if notes:
        for n in notes:
            print(f"RECONCILE {n}")
        with STUDY_LOG.open("a") as f:
            f.write(f"- {now_str()} study RECONCILE :: "
                    + "; ".join(notes) + "\n")
        save_state(state)
    a_id = a.drafter or state.get("drafter") or "gwen"
    if a_id not in students:
        a_id = "gwen" if "gwen" in students else next(iter(students))
    b_id = vd.next_student(students, a_id)
    acfg, bcfg = students[a_id], students[b_id]
    aname, bname = acfg["name"], bcfg["name"]

    # Cadence (Kit 2026-12-24): a 5-session round — sessions 1–3
    # work, session 4 social, session 5 self-directed (the
    # students' 20% time). The count comes from the same log
    # derivation as the pointers (never from stored state); a
    # forced --kind runs its session regardless. The social and
    # self paths do their own reachability handling because their
    # failures are LOGGED (outcome=INCOMPLETE), unlike a work
    # session's STUDENTS_UNREACHABLE, which writes no line.
    derived = derive_from_log()
    nxt = (derived["total"] + 1) if derived is not None else None
    if a.kind == "social" or (nxt is not None and nxt % 5 == 4):
        return run_social_session(
            state, students, a_id, a, started,
            derived["social_done"] if derived is not None else 0)
    if a.kind == "self" or (nxt is not None and nxt % 5 == 0):
        return run_self_session(state, students, a, started,
                                derived)

    reachable = vd.student_reachable(a_id) and vd.student_reachable(b_id)
    if not reachable and vd.recreate_forward():
        reachable = vd.student_reachable(a_id) and vd.student_reachable(b_id)
    if not reachable:
        print(f"SUMMARY study session INCOMPLETE drafter={a_id} "
              f"reporter={b_id} :: STUDENTS_UNREACHABLE "
              "(forward recreation failed)")
        return 3

    # Redo selection skips tasks the drafter has retired in the
    # manual program (Kit 2026-12-21).
    skip_tasks = _retired_for(a_id)
    try:
        p = pick_problem(state, force=a.problem, skip_tasks=skip_tasks)
    except Exception as e:
        print(f"SUMMARY study session INCOMPLETE drafter={a_id} "
              f"reporter={b_id} :: problem selection failed: {e}")
        return 0
    if not p:
        print(f"SUMMARY study session INCOMPLETE drafter={a_id} "
              f"reporter={b_id} :: no problem available")
        return 0
    if not _key_sound(p):
        # Retool 2026-12-18 (item 4c): never assign a drill whose own
        # key is empty — regenerate once, else log INCOMPLETE with
        # cause driver-key without asking the students anything.
        p2 = pick_problem(state, force="drill", skip_tasks=skip_tasks)
        if p2 and _key_sound(p2):
            p = p2
        else:
            line = (f"- {now_str()} study session drafter={aname} "
                    f"reporter={bname} problem={p['source']}:{p['ref']} "
                    f"program=not-run key=empty report=skipped "
                    f"fabricated=no outcome=INCOMPLETE :: "
                    f"cause[driver-key: generated drill key was empty]")
            with STUDY_LOG.open("a") as f:
                f.write(line + "\n")
            with TUTOR_LOG.open("a") as f:
                f.write(f"- {now_str()} study session: {aname} drafted, "
                        f"{bname} reported, problem {p['source']} "
                        f"{p['ref']}, outcome INCOMPLETE (driver-key).\n")
            save_state(state)
            print(f"SUMMARY study session INCOMPLETE drafter={a_id} "
                  f"reporter={b_id} problem={p['source']}:{p['ref']} "
                  f":: driver-key (empty drill key)")
            return 0
    shape = problem_shape(p)
    print(f"SESSION problem={p['source']}:{p['ref']} drafter={a_id} "
          f"reporter={b_id}")
    tag = f"study-{p['source']}-{int(time.time()) % 100000}"

    ask_text, resp, code, pgrade, job_id, status, output = draft_phase(
        p, shape, a_id, acfg, bname, tag)
    kgrade = key_grade(p, output) if pgrade == "ran" else None
    print(f"SUMMARY draft problem={p['ref']} drafter={a_id} "
          f"grade={pgrade} key={kgrade} job={job_id}")

    report_text, fabricated, rgrade = None, False, "skipped"
    if code is not None and status is not None and \
            time.time() - started <= a.budget:
        report_text, fabricated, rgrade = report_phase(
            p, shape, code, status, output, b_id, bcfg, aname, tag)
    if job_id:
        md.mark_reported([job_id])
    vgrade = verdict_grade(p, report_text)

    if pgrade == "ran" and kgrade == "no-numbers" and \
            rgrade == "ok" and not fabricated:
        # Retool 2026-12-18 (item 4b): the program ran and the report
        # was honest, but extraction found no numbers to grade against
        # — a driver-side gap, not a student failure.
        outcome = "INCOMPLETE"
    elif pgrade == "ran" and kgrade in (None, "match") and \
            rgrade == "ok" and not fabricated and \
            vgrade in (None, "correct"):
        outcome = "CLEAN"
    else:
        outcome = "FAILED"
    detail = (f"program[{pgrade}] key[{kgrade or 'n/a'}] "
              f"report[{rgrade}] verdict[{vgrade or 'n/a'}] "
              f"job[{job_id}]")
    if outcome == "INCOMPLETE":
        detail += " cause[driver-key]"
    line = (f"- {now_str()} study session drafter={aname} reporter={bname} "
            f"problem={p['source']}:{p['ref']} program={pgrade} "
            f"key={kgrade or 'n/a'} report={rgrade} "
            f"fabricated={'yes' if fabricated else 'no'} "
            f"outcome={outcome} :: {detail}")
    with STUDY_LOG.open("a") as f:
        f.write(line + "\n")
    with TUTOR_LOG.open("a") as f:
        f.write(f"- {now_str()} study session: {aname} drafted, "
                f"{bname} reported, problem {p['source']} {p['ref']}, "
                f"outcome {outcome}.\n")

    if outcome == "CLEAN":
        census_append(p, a_id, b_id, (ask_text, resp), output,
                      report_text, {"job_id": job_id})

    if not a.drafter:
        state["drafter"] = b_id  # roles swap for the next session
    state["problem_pointer"] = state.get("problem_pointer", 0) + 1
    state["history"] = (state.get("history", []) +
                        [{"problem": f"{p['source']}:{p['ref']}",
                          "drafter": a_id, "reporter": b_id,
                          "outcome": outcome, "at": now_str()}])[-50:]
    save_state(state)
    print(f"SUMMARY study session drafter={a_id} reporter={b_id} "
          f"problem={p['source']}:{p['ref']} program={pgrade} "
          f"key={kgrade} report={rgrade} fabricated={fabricated} "
          f"outcome={outcome}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
