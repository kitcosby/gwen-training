#!/usr/bin/env python3
"""verify_driver.py — one independent-verification cycle for Gwen.

Kit's design (2026-11-03): Qwen works on her OWN copies and runs an
INDEPENDENT verification pipeline. Each cycle:

  1. Pick the next claim from verify_bank.json (rotation in
     verify_state.json). Claims are proved-record statements (some
     deliberately FALSE) with hidden numeric keys Gwen never sees.
  2. Ask Gwen (gwen_ask.py via the Ollama forward) to write ONE program
     that checks the claim, plus a PREDICTION of its printed values.
  3. Stage HER program into the calculation pipeline as
     requested_by='gwen' (SQL is confined to her own copies by the
     runner) and wait for the pipeline to run it on the laptop.
  4. Show her the printed output; she returns a verdict (SUPPORTS /
     DOES NOT SUPPORT / UNSURE — UNSURE counts as DOES NOT SUPPORT,
     Kit's standing rule).
  5. Grade on this side: the pipeline numbers must match the hidden
     key (program check) AND her verdict must match the keyed truth.
     Outcome: VERIFIED / PROGRAM_MISMATCH / VERDICT_MISMATCH /
     INCOMPLETE (infrastructure only — never her failure).
  6. Append one line to verification_ledger.md and print a SUMMARY
     line for the caller (cron digest / interactive run).

Her verdicts change no record status: the bank's claims are already
proved/known; this pipeline measures HER reliability as a checker and
builds the verified-example census for the fine-tune dataset.

Two-student class (2026-12-14): Dee (deepseek-r1:1.5b) joined Gwen in
this pipeline — same bank, cycles alternating between the students in
students.json, the turn passing only on GRADED cycles. Collaborative,
not competitive: no comparative scoring is kept anywhere.

Class growth (2026-12-24): Quinn (qwen3:0.6b) enrolled as the third
student; Dex's enrollment waits on his Ollama model import. The turn
rotation is roster-order generic (next_student over students.json),
so the derived next student is simply whoever follows the last
GRADED cycle's student in roster order, wrapping.
"""
import json, os, re, subprocess, sys, time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo("America/Los_Angeles")

HERE = Path(__file__).resolve().parent
BANK = HERE / "verify_bank.json"
STATE = HERE / "verify_state.json"
LEDGER = HERE / "verification_ledger.md"
STAGE = HERE / "stage_calc.py"
GWEN_ASK = Path.home() / "workspace/gwen/training/gwen_ask.py"
WRAPPER = Path.home() / "workspace/lampy-ssh.sh"
PSQL = "/usr/local/pgsql/bin/psql"
DEFS = ("cxp = tan(x) + |sec(x)|; srx = cot(x) + |csc(x)|; crx = 1/cxp; "
        "sxp = 1/srx; urx = srx - crx; uxp = cxp - sxp; krx = srx + crx; "
        "kxp = sxp + cxp. Angles are in DEGREES - convert to radians in code.")

# Two-student class (Kit 2026-12-14): Gwen and Dee share this pipeline
# collaboratively — same bank, alternating GRADED cycles, no comparative
# scoring. students.json is the roster; if it is missing or unreadable
# the fallback below reproduces the pre-2026-12-14 Gwen-only behavior.
# (Roster grew 2026-12-24 — Quinn enrolled; rotation is roster-generic.)
STUDENTS_F = HERE / "students.json"
_FALLBACK_STUDENTS = {"gwen": {"name": "Gwen", "model": "gwen:latest",
                               "requested_by": "gwen", "reported_by": "gwen"}}


def load_students():
    try:
        data = json.loads(STUDENTS_F.read_text())
        if isinstance(data, dict) and data:
            return data
    except Exception:
        pass
    return dict(_FALLBACK_STUDENTS)


def next_student(students, current):
    ids = list(students)
    return ids[(ids.index(current) + 1) % len(ids)] if current in ids else ids[0]


def successor(students, current, asof=None):
    """Next student after `current` in roster order (wrapping), as
    of a log entry's date. Students whose students.json 'enrolled'
    date is later than `asof` were not in the rotation yet and are
    skipped: a turn that was passed before a student enrolled
    stands as passed. (Roster-growth seam, 2026-12-24: Dee's v07
    graded 2026-12-23 and passed the turn to Gwen; Quinn enrolled
    2026-12-24 and must not insert himself ahead of that passed
    turn when the state is re-derived from the ledger — Gwen keeps
    v08, and Quinn joins the rotation from the next pass.) With no
    `asof`, this is exactly next_student over the live roster."""
    ids = [sid for sid, cfg in students.items()
           if asof is None
           or cfg.get("enrolled", "0000-00-00") <= asof]
    if current not in ids:
        ids = list(students)
    return ids[(ids.index(current) + 1) % len(ids)] if ids else current


# ---------------- log-derived state (Kit 2026-12-23) ----------------
# verify_state.json is a CACHE. The append-only verification ledger
# is the record: the rotation position and the student turn are
# re-derived from it at startup, and the log wins any disagreement
# (stored pointers have been lost/reset before — Kit's standing
# complaint, first seen with the rewrite-polish scanner index). The
# state's `history` array stays stored: it is a mirror of the ledger,
# not a counter, and no decision reads it.

_LEDGER_LINE = re.compile(
    r"^- (\d{4}-\d{2}-\d{2}) \d{2}:\d{2} \w+ task (v\d+) \[[^\]]+\]"
    r"(?: student (\w+))? outcome (\w+) — ")


def _parse_ledger():
    """Cycle entries from verification_ledger.md, oldest first:
    [{task, student, outcome}]. Lines that are not cycle lines
    (multi-line error text carried inside a cycle's detail) are
    skipped. Cycles before the two-student class (2026-12-14) carry
    no student field — Gwen was the only student then. Returns None
    when the ledger is missing (nothing to derive from)."""
    if not LEDGER.exists():
        return None
    by_name = {cfg.get("name"): sid
               for sid, cfg in load_students().items()}
    entries = []
    for line in LEDGER.read_bytes().decode("utf-8", "replace").splitlines():
        m = _LEDGER_LINE.match(line)
        if not m:
            continue
        sid = by_name.get(m.group(3), "gwen") if m.group(3) else "gwen"
        entries.append({"task": m.group(2), "student": sid,
                        "outcome": m.group(4), "date": m.group(1)})
    return entries


def derive_state():
    """(derived, stats) computed from the ledger alone; (None, None)
    when the ledger is unavailable. derived = {'next': bank index,
    'student': id}. Rotation advances only on GRADED cycles
    (INCOMPLETE does not advance), and the student turn passes only
    on graded cycles — so both derive from the last graded entry."""
    entries = _parse_ledger()
    if entries is None:
        return None, None
    bank_ids = [t["id"] for t in json.loads(BANK.read_text())]
    graded = [e for e in entries if e["outcome"] != "INCOMPLETE"]
    stats = {"cycles": len(entries), "graded": len(graded),
             "rotation_graded": 0, "rotation_verified": 0}
    if not graded:
        return {"next": 0, "student": next(iter(load_students()))}, stats
    last = graded[-1]
    derived = {
        "next": (bank_ids.index(last["task"]) + 1) % len(bank_ids)
                if last["task"] in bank_ids else 0,
        # As-of the last graded cycle's date: a student who enrolled
        # after that cycle does not displace the turn it passed.
        "student": successor(load_students(), last["student"],
                             asof=last.get("date"))}
    # Current rotation = graded cycles since the last graded pass of
    # the bank's final task.
    cut = -1
    for i, e in enumerate(graded):
        if e["task"] == bank_ids[-1]:
            cut = i
    cur = graded[cut + 1:]
    stats["rotation_graded"] = len(cur)
    stats["rotation_verified"] = sum(
        1 for e in cur if e["outcome"] == "VERIFIED")
    return derived, stats


def reconcile_state(state):
    """Correct state['next'] / state['student'] from the ledger.
    Returns human-readable correction notes (empty when the cache
    already agrees with the log, or the ledger is missing)."""
    derived, _stats = derive_state()
    if derived is None:
        return []
    notes = []
    for field in ("next", "student"):
        if state.get(field) != derived[field]:
            notes.append(f"{field}: {state.get(field)!r} -> "
                         f"{derived[field]!r} (ledger wins)")
            state[field] = derived[field]
    return notes


def save_state(state):
    """Write-then-readback: a state write that did not land must
    never pass silently."""
    tmp = Path(str(STATE) + ".tmp")
    tmp.write_text(json.dumps(state, indent=1))
    if json.loads(tmp.read_text()) != state:
        raise RuntimeError(
            f"verify_state write verification failed (tmp) for {STATE}")
    os.replace(tmp, STATE)
    if json.loads(STATE.read_text()) != state:
        raise RuntimeError(
            f"verify_state write verification failed (readback) for {STATE}")


def sh(cmd, timeout=120, inp=None):
    return subprocess.run(cmd, input=inp, capture_output=True, text=True, timeout=timeout)


def student_reachable(student="gwen"):
    model = load_students().get(student, {}).get("model", "gwen:latest")
    p = sh(["curl", "-s", "-m", "10", "http://127.0.0.1:11434/api/tags"], timeout=20)
    return model in (p.stdout or "")


def gwen_reachable():
    return student_reachable("gwen")


def recreate_forward():
    # Since 2026-11-12 the distro is its own tailnet node (lampy,
    # 100.123.143.78; Tailscale Serve maps its :22 to sshd-lampy), so the
    # forward lands directly in the distro and its target is the distro's
    # own localhost — no Windows hop, no `wsl -d lampy` prefix. (Before
    # 2026-11-12 this went via muse@100.84.178.5 with the distro eth0 IP
    # as the forward target.)
    # NOTE: ssh -f forks a daemon that inherits our pipes; a plain
    # subprocess.run(capture_output) waits on those pipes until timeout
    # even though the tunnel is up (hit live 2026-11-03). Detach fully
    # and judge success by reachability, not by the parent process.
    proc = subprocess.Popen(
        ["ssh", "-i", str(Path.home() / ".ssh/id_toe"),
         "-o", f"ProxyCommand={Path.home()}/workspace/toetop-ssh-proxy.sh %h %p",
         "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=accept-new",
         "-o", "ConnectTimeout=45", "-o", "ExitOnForwardFailure=yes",
         "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=3",
         "-L", "11434:127.0.0.1:11434", "-N", "-f", "root@100.123.143.78"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        pass  # tunnel may still be up; reachability decides
    for _ in range(6):
        if gwen_reachable():
            return True
        time.sleep(5)
    return gwen_reachable()


def ask_gwen(prompt_text, tag, student="gwen"):
    model = load_students().get(student, {}).get("model", "gwen:latest")
    pf = HERE / f".ask-{tag}.prompt.md"
    pf.write_text(prompt_text)
    try:
        p = sh([sys.executable, str(GWEN_ASK), str(pf), model], timeout=1000)
        out = p.stdout or ""
        return out if "---META---" in out else None
    except subprocess.TimeoutExpired:
        return None
    finally:
        pf.unlink(missing_ok=True)


def job_row(job_id):
    sql = (f"SELECT status, COALESCE(result,'') FROM calc_jobs WHERE id={job_id}")
    remote = f"echo \"{sql}\" | {PSQL} -h 127.0.0.1 -U postgres -d gwen_training -tA -F '|'\n"
    p = sh([str(WRAPPER), "bash"], inp=remote, timeout=90)
    lines = [l for l in (p.stdout or "").splitlines() if l and not l.startswith("Warning:")]
    if not lines:
        return None, ""
    parts = lines[0].split("|", 1)
    return parts[0], (parts[1] if len(parts) > 1 else "") + "\n" + "\n".join(lines[1:])


def parse_numbers(task, output):
    got = {}
    if task["kind"] == "sql":
        m = re.search(r"check_value\s*\n\s*-+\s*\n\s*(-?\d+)", output)
        if m:
            got["check_value"] = float(m.group(1))
        return got
    for label in task["labels"]:
        m = re.search(rf"{label}\s*=\s*(-?[\d]+(?:\.[\d]*)?(?:[eE][-+]?\d+)?)", output)
        if m:
            got[label] = float(m.group(1))
    return got


def main():
    bank = json.loads(BANK.read_text())
    state = json.loads(STATE.read_text()) if STATE.exists() else {"next": 0, "history": []}
    students = load_students()
    if "--reconcile-check" in sys.argv:
        derived, stats = derive_state()
        print("RECONCILE-CHECK verify_driver (log = verification_ledger.md)")
        if derived is None:
            print("  ledger missing — nothing derivable; stored state kept")
            return 0
        for field in ("next", "student"):
            mark = "OK" if state.get(field) == derived[field] \
                else "MISMATCH (log wins at startup)"
            print(f"  {field}: stored={state.get(field)!r} "
                  f"derived={derived[field]!r} {mark}")
        print(f"  ledger: cycles={stats['cycles']} graded={stats['graded']} "
              f"graded this rotation={stats['rotation_graded']} "
              f"VERIFIED this rotation={stats['rotation_verified']}")
        print("  history: stored (mirror of the ledger; no decision reads it)")
        return 0
    # Log wins: correct the cached rotation position and student turn
    # from the ledger before anything reads them. (A correction is
    # printed, never silent; finish() persists it with the cycle.)
    for note in reconcile_state(state):
        print(f"RECONCILE {note}")
    # Active student: --student wins (testing / forced runs), else the
    # persisted rotation pointer, else Gwen (pre-2026-12-14 behavior).
    student = state.get("student", "gwen")
    if "--student" in sys.argv:
        student = sys.argv[sys.argv.index("--student") + 1]
    if student not in students:
        student = "gwen" if "gwen" in students else next(iter(students))
    scfg = students[student]
    sname = scfg["name"]
    task = bank[state["next"] % len(bank)]
    # Ledger/state timestamps are Kit-local (America/Los_Angeles), NOT the
    # VM's UTC clock. Fixed 2026-11-03 nightly sweep: previously
    # datetime.now() on this UTC VM was written out mislabeled as "PST"
    # (e.g. the 10:08 PT cycle logged as 18:08 PST).
    now = datetime.now(LOCAL_TZ).strftime("%Y-%m-%d %H:%M %Z")
    staged_ids = []

    def finish(outcome, detail):
        if staged_ids:  # this cycle is the report path for its jobs
            idlist = ",".join(str(i) for i in staged_ids)
            try:
                sh([str(WRAPPER), "bash"],
                   inp=f"echo \"UPDATE calc_jobs SET reported_at=now() WHERE id IN ({idlist})\" | "
                       f"{PSQL} -h 127.0.0.1 -U postgres -d gwen_training\n", timeout=90)
            except Exception:
                pass
        state["next"] = (state["next"] + 1) % len(bank) if outcome != "INCOMPLETE" else state["next"]
        # Student rotation mirrors the task rotation: the turn passes
        # to the classmate only on a GRADED cycle; an INCOMPLETE cycle
        # keeps the same student (and the same task).
        state["student"] = next_student(students, student) if outcome != "INCOMPLETE" else student
        state["history"].append({"task": task["id"], "outcome": outcome,
                                 "student": student, "at": now})
        save_state(state)
        with LEDGER.open("a") as f:
            f.write(f"- {now} task {task['id']} [{task['kind']}] student {sname} outcome {outcome} — {detail}\n")
        print(f"SUMMARY task={task['id']} kind={task['kind']} student={student} outcome={outcome} :: {detail}")
        return 0

    if not student_reachable(student) and not recreate_forward():
        return finish("INCOMPLETE", f"GWEN_UNREACHABLE (forward recreation failed; student {sname})")

    lines_req = "\n".join(f"{l} = <number>" for l in task["labels"])
    if task["kind"] == "sql":
        p1 = (f"You are {sname}, the independent verifier in a calculation pipeline. Check this claim "
              f"yourself with one SQL query against this database (your own copy). Do NOT trust it.\n"
              f"CLAIM: {task['claim']}\n"
              f"The query must return one row, one column, aliased AS check_value.\n"
              f"Write the query in a single ```sql block. After the block, one line: "
              f"PREDICTION: check_value = <the number you expect>. Nothing else.")
    else:
        p1 = (f"You are {sname}, the independent verifier in a calculation pipeline. Check this claim "
              f"yourself with a {task['lang']} program. Do NOT trust it.\n"
              f"DEFINITIONS: {DEFS}\nCLAIM: {task['claim']}\n{task.get('compute','')}\n"
              f"Your program must PRINT exactly these lines, with real computed numbers:\n{lines_req}\n"
              f"Write the program in a single ```{task['lang']} block. After the block, one line: "
              f"PREDICTION: <the values you expect printed>. Nothing else.")
    aliases = {"wolfram": "wolfram|wl|mathematica", "python": "python|py", "sql": "sql"}[task["lang"]]

    job_id, status, result, pred_txt = None, None, "", "(none given)"
    feedback = ""
    for attempt in (1, 2):
        resp = ask_gwen(p1 + feedback, f"{task['id']}-prog{attempt}", student=student)
        if resp is None:
            return finish("INCOMPLETE", "GWEN_ASK_FAILED on the program ask")
        m = re.search(rf"```(?:{aliases})\s*\n(.*?)```", resp, re.S)
        if not m:
            feedback = ("\n\nIMPORTANT: your last reply had no code block. Reply with ONLY the "
                        "code block and the PREDICTION line, as instructed.")
            continue
        code = m.group(1)
        pred = re.search(r"PREDICTION:\s*(.+)", resp)
        pred_txt = pred.group(1).strip()[:120] if pred else "(none given)"
        codefile = HERE / f".job-{task['id']}.txt"
        codefile.write_text(code)
        args = [sys.executable, str(STAGE), "--kind", task["kind"], "--by", scfg["requested_by"]]
        if task["kind"] == "sql":
            args += ["--db", task["db"]]
        args.append(str(codefile))
        sp = sh(args, timeout=180)
        codefile.unlink(missing_ok=True)
        ids = [l for l in (sp.stdout or "").split() if l.isdigit()]
        if not ids:
            return finish("INCOMPLETE", f"staging failed: {(sp.stderr or '')[:150]}")
        job_id = int(ids[-1])
        staged_ids.append(job_id)
        status, result = None, ""
        for _ in range(72):  # up to ~12 min
            status, result = job_row(job_id)
            if status in ("done", "failed"):
                break
            time.sleep(10)
        if status not in ("done", "failed"):
            return finish("INCOMPLETE", f"job {job_id} did not finish in time (status {status})")
        if status == "failed":
            first_err = next((l for l in result.splitlines() if l.strip()), "")[:150]
            if attempt == 1:
                feedback = (f"\n\nIMPORTANT: your program ran and FAILED with this error: {first_err}. "
                            f"Fix the program so it runs and prints the required lines.")
                continue
            return finish("PROGRAM_MISMATCH", f"job {job_id} {sname}'s program failed twice: {first_err} | prediction: {pred_txt}")
        if not parse_numbers(task, result) and attempt == 1:
            feedback = ("\n\nIMPORTANT: your program ran but printed NONE of the required labeled "
                        "lines. Print each quantity on its own line exactly as: label = value.")
            continue
        break

    got = parse_numbers(task, result)
    tol = task["tol"]
    program_ok = all(l in got and abs(got[l] - v) <= max(tol, 0.0 if tol else 0)
                     for l, v in task["expect"].items()) if tol else \
                 all(l in got and got[l] == v for l, v in task["expect"].items())

    p2 = (f"Your program ran in the pipeline. Its printed output was:\n{result.strip()[:1500]}\n"
          f"The claim was: {task['claim']}\n"
          f"Write exactly one verdict line: VERDICT: SUPPORTS or VERDICT: DOES NOT SUPPORT or "
          f"VERDICT: UNSURE - then one short line naming the printed numbers you relied on. "
          f"Judge only from the printed output, never from memory.")
    resp2 = ask_gwen(p2, f"{task['id']}-verdict", student=student)
    if resp2 is None:
        return finish("INCOMPLETE", f"job {job_id} ran (program_ok={program_ok}) but the verdict ask failed")
    vm = re.search(r"VERDICT:\s*(DOES NOT SUPPORT|SUPPORTS|UNSURE)", resp2)
    verdict_raw = vm.group(1) if vm else "UNSURE"
    verdict = "DOES NOT SUPPORT" if verdict_raw in ("DOES NOT SUPPORT", "UNSURE") else "SUPPORTS"
    detail = (f"job {job_id} numbers {got} vs key {task['expect']}; {sname}'s verdict {verdict_raw} "
              f"(effective {verdict}, keyed truth {task['truth']}); prediction: {pred_txt}")
    if not program_ok:
        return finish("PROGRAM_MISMATCH", detail)
    if verdict != task["truth"]:
        return finish("VERDICT_MISMATCH", detail)
    return finish("VERIFIED", detail)


if __name__ == "__main__":
    sys.exit(main())
