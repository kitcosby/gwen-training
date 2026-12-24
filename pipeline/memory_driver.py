#!/usr/bin/env python3
"""memory_driver.py — daily memory sessions for the students.

Kit's order 2026-12-24: each enrolled student keeps memories in the
artifact_ledger database on Lampy, the way the other team members do.
One run = one short session per student, iterating the whole roster
in students.json order (Gwen, Dee, Quinn, …):

  1. GROUND — collect the student's own recent training activity
     from the source logs (manual_log.md, study_log.md,
     verification_ledger.md; last ~48h). The grounding goes into the
     prompt so the memory is about real events, not invention.
  2. ASK 1 (work memory) — in their own words: what they worked on
     and what they learned or found hard.
  3. ASK 2 (personal memory) — in their own words: something about
     themselves — how they work, what they prefer, what they are.
  4. FILE — each usable answer is inserted VERBATIM (whitespace trim
     only; no paraphrase, no cleanup) into artifact_ledger:
     work_memories (task='student-memory-session') and
     personal_memories (kind='self-description'), both with
     source='cron:gwen-memory-session'.

Honesty rules: a student who is unreachable, whose ask fails, or
whose answer is empty writes NOTHING for that slot — the skip and
its cause are logged instead. The driver never invents or pads a
memory. One work + one personal memory per student per run, max.

DB writes go through the house route: ~/workspace/lampy-ssh2.sh
running psql as postgres on artifact_ledger (the same route the
gwen-tutor cron's work-memory write uses). Asks go through
manual_driver.ask / verify_driver's Ollama-forward discipline —
nothing on port 11434 is ever killed or re-listened here.

Lock discipline mirrors the other drivers (35-minute staleness,
dead-pid takeover). Speech: the driver prints SUMMARY lines; the
calling cron applies the speech rules. Exit codes: 0 session ran
(any outcome), 3 no student reachable.
"""
import argparse, json, os, re, secrets, subprocess, sys, time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo("America/Los_Angeles")
HERE = Path(__file__).resolve().parent
TRAINING = Path.home() / "workspace/gwen/training"
MEMORY_LOG = TRAINING / "memory_log.md"
LOCK_F = TRAINING / "memory_driver.lock"
MANUAL_LOG = TRAINING / "manual_log.md"
STUDY_LOG = TRAINING / "study_log.md"
LEDGER = HERE / "verification_ledger.md"
WRAPPER2 = Path.home() / "workspace/lampy-ssh2.sh"
PSQL_CMD = "psql -h 127.0.0.1 -U postgres -d artifact_ledger -tA"

sys.path.insert(0, str(HERE))
import verify_driver as vd  # load_students, student_reachable, recreate_forward
import manual_driver as md  # ask (480s cap), now_str

TASK = "student-memory-session"
SOURCE = "cron:gwen-memory-session"
PERSONAL_KIND = "self-description"
GROUNDING_PER_FILE = 8
GROUNDING_LINE_CHARS = 280


def now_str():
    return md.now_str()


def clean(resp):
    """The student's words: gwen_ask's own ---META--- trailer is
    driver framing, not content; surrounding whitespace is trimmed.
    Nothing else is touched."""
    if resp is None:
        return None
    return resp.split("---META---")[0].strip()


# ---------------- lock (mirrors study_driver) ----------------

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


# ---------------- artifact_ledger writes ----------------

def _psql(sql, timeout=90):
    """Run SQL on artifact_ledger via the house route. Returns the
    psql stdout text, or None on transport/tool failure."""
    try:
        p = subprocess.run([str(WRAPPER2), PSQL_CMD], input=sql,
                           capture_output=True, text=True, timeout=timeout)
    except (subprocess.TimeoutExpired, OSError):
        return None
    if p.returncode != 0:
        return None
    lines = [l for l in (p.stdout or "").splitlines()
             if l.strip() and not l.startswith("Warning:")]
    return "\n".join(lines)


def _dollar_quote(text):
    """Dollar-quote a verbatim string for SQL, with a random tag the
    text provably does not contain."""
    while True:
        tag = "$mem" + secrets.token_hex(4) + "$"
        if tag not in text:
            return tag + text + tag


def actor_id(student_id):
    out = _psql(f"SELECT id FROM actors WHERE name = '{student_id}';")
    if out is None:
        return None
    m = re.search(r"\d+", out)
    return int(m.group(0)) if m else None


def insert_work_memory(actor, summary):
    sql = ("INSERT INTO work_memories (actor_id, task, summary, outcome, source) "
           f"VALUES ({actor}, '{TASK}', {_dollar_quote(summary)}, 'pass', "
           f"'{SOURCE}') RETURNING id;")
    out = _psql(sql)
    if out is None:
        return None
    m = re.search(r"\d+", out)
    return int(m.group(0)) if m else None


def insert_personal_memory(actor, memory):
    sql = ("INSERT INTO personal_memories (actor_id, memory, kind, source) "
           f"VALUES ({actor}, {_dollar_quote(memory)}, '{PERSONAL_KIND}', "
           f"'{SOURCE}') RETURNING id;")
    out = _psql(sql)
    if out is None:
        return None
    m = re.search(r"\d+", out)
    return int(m.group(0)) if m else None


# ---------------- grounding ----------------

_LINE_DATE = re.compile(r"^- (\d{4})-(\d{2})-(\d{2}) ")


def _recent_lines(path, name, cutoff):
    """Lines from one log dated on/after cutoff that mention the
    student's display name; the last GROUNDING_PER_FILE of them,
    each truncated. Missing log -> []."""
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        m = _LINE_DATE.match(line)
        if not m:
            continue
        try:
            d = datetime(int(m.group(1)), int(m.group(2)),
                         int(m.group(3))).date()
        except ValueError:
            continue
        if d < cutoff or name not in line:
            continue
        out.append(line[2:][:GROUNDING_LINE_CHARS])
    return out[-GROUNDING_PER_FILE:]


def grounding_for(name):
    cutoff = (datetime.now(LOCAL_TZ) - timedelta(hours=48)).date()
    sections = []
    for label, path in (("Tutor sessions (manual log)", MANUAL_LOG),
                        ("Study-group sessions (study log)", STUDY_LOG),
                        ("Verification cycles (ledger)", LEDGER)):
        rows = _recent_lines(path, name, cutoff)
        if rows:
            sections.append(label + ":\n" + "\n".join("- " + r for r in rows))
    if not sections:
        return ("The training logs show no sessions for you in the "
                "last two days.")
    return "\n\n".join(sections)


# ---------------- one student ----------------

def run_student(sid, cfg, deadline):
    """Returns a result dict: {work: ('wrote', id) | ('skipped', cause),
    personal: same, reachable: bool}."""
    name = cfg["name"]
    res = {"work": ("skipped", "not-run"), "personal": ("skipped", "not-run"),
           "reachable": False}

    reachable = vd.student_reachable(sid)
    if not reachable and vd.recreate_forward():
        reachable = vd.student_reachable(sid)
    if not reachable:
        res["work"] = ("skipped", "student-unreachable")
        res["personal"] = ("skipped", "student-unreachable")
        return res
    res["reachable"] = True

    actor = actor_id(sid)
    if actor is None:
        res["work"] = ("skipped", "actor-lookup-failed")
        res["personal"] = ("skipped", "actor-lookup-failed")
        return res

    ground = grounding_for(name)
    tag = f"memory-{sid}-{int(time.time()) % 100000}"

    if time.time() > deadline:
        res["work"] = ("skipped", "budget-exhausted")
    else:
        work_prompt = (
            f"You are {name}, a student in the Lampy administrator "
            "training program. Once a day you write two short "
            "memories in your own words for the class record. They "
            "are stored exactly as you write them.\n\n"
            "Here is what the training logs show about your recent "
            f"sessions (last two days):\n{ground}\n\n"
            "First memory — your WORK memory. In your own words, "
            "write a few sentences of plain text: what you worked on "
            "recently, and what you learned or found hard. Base it "
            "on the log lines above; do not invent sessions that are "
            "not in the log. Write only the memory itself.")
        text = clean(md.ask(work_prompt, f"{tag}-work", student=sid))
        if text is None:
            res["work"] = ("skipped", "ask-failed")
        elif not text:
            res["work"] = ("skipped", "empty-answer")
        else:
            rid = insert_work_memory(actor, text)
            res["work"] = ("wrote", rid) if rid is not None \
                else ("skipped", "db-write-failed")

    if time.time() > deadline:
        res["personal"] = ("skipped", "budget-exhausted")
    else:
        personal_prompt = (
            f"You are {name}, a student in the Lampy administrator "
            "training program. This is the second of your two daily "
            "memories, stored exactly as you write it.\n\n"
            "Second memory — a PERSONAL memory. In your own words, "
            "write a few sentences of plain text, in the first "
            "person, about yourself: how you work, what you prefer, "
            "what you find easy or hard, what you are. Write only "
            "the memory itself.")
        text = clean(md.ask(personal_prompt, f"{tag}-personal",
                            student=sid))
        if text is None:
            res["personal"] = ("skipped", "ask-failed")
        elif not text:
            res["personal"] = ("skipped", "empty-answer")
        else:
            rid = insert_personal_memory(actor, text)
            res["personal"] = ("wrote", rid) if rid is not None \
                else ("skipped", "db-write-failed")
    return res


def _fmt(slot):
    kind, val = slot
    return f"wrote id={val}" if kind == "wrote" else f"skipped:{val}"


# ---------------- session ----------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=2400,
                    help="overall seconds budget for the whole run")
    ap.add_argument("--student", default=None,
                    choices=list(vd.load_students()),
                    help="run only this student (testing); default: all")
    a = ap.parse_args()

    if _lock_held(LOCK_F):
        print("SUMMARY memory session skipped: memory_driver lock held")
        return 0
    LOCK_F.write_text(f"{now_str()} pid {os.getpid()}")
    try:
        return run(a)
    finally:
        LOCK_F.unlink(missing_ok=True)


def run(a):
    deadline = time.time() + a.budget
    students = vd.load_students()
    ids = [a.student] if a.student else list(students)
    any_reachable = False
    wrote_any = False
    for sid in ids:
        res = run_student(sid, students[sid], deadline)
        any_reachable = any_reachable or res["reachable"]
        wrote_any = wrote_any or res["work"][0] == "wrote" \
            or res["personal"][0] == "wrote"
        line = (f"- {now_str()} memory session student={students[sid]['name']} "
                f"work={_fmt(res['work'])} personal={_fmt(res['personal'])}")
        with MEMORY_LOG.open("a") as f:
            f.write(line + "\n")
        print(f"SUMMARY memory session student={sid} "
              f"work={_fmt(res['work'])} personal={_fmt(res['personal'])}")
    if not any_reachable:
        print("SUMMARY memory session INCOMPLETE :: STUDENTS_UNREACHABLE "
              "(forward recreation failed)")
        return 3
    print(f"SUMMARY memory session done students={len(ids)} "
          f"wrote_any={'yes' if wrote_any else 'no'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
