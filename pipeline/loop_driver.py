#!/usr/bin/env python3
"""loop_driver.py — Pedagogy v2 training sessions for Gwen (Kit adopted
2026-11-06; design: ~/workspace/gwen/training/PEDAGOGY_V2.md).

One run = one session: a single focus skill, up to --loops loops at that
skill's current scaffold level. Each loop is the atomic unit:

    Predict -> Program -> Run (pipeline, verbatim) -> Quote -> Verdict

Grading is per-leg and machine-checked against keys the driver computes
itself (trig keys from the definitions, SQL keys from a pre-pass against
the lab copies). Level movement per skill: 3 consecutive clean loops ->
one level less scaffold; 2 consecutive failures -> one level more. S6
(composition / the parked briefs) unlocks when S2..S5 are all at L0 with
a clean recent record; the driver only records the unlock.

Clean loops are also SFT census: the real 5-message exchange (drill
prompt / Gwen's actual program reply / real printed output / her actual
quote+verdict reply) is appended to finetune/loop_census.jsonl and
inserted into gwen_training.examples under dataset 'gwen-sft-v2'
(idempotent on content hash).

Speech: the driver prints SUMMARY lines; the calling cron applies the
tutor speech rules. Exit codes: 0 session ran (any outcome), 3 Gwen
unreachable.
"""
import argparse, hashlib, json, math, os, re, sys, time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo("America/Los_Angeles")
HERE = Path(__file__).resolve().parent
TRAINING = Path.home() / "workspace/gwen/training"
FINETUNE = Path.home() / "workspace/gwen/finetune"
MATRIX_F = TRAINING / "skills_matrix.json"
LOOP_LOG = TRAINING / "loop_log.md"
TUTOR_LOG = TRAINING / "tutor/log.md"
LOCK_F = TRAINING / "loop_driver.lock"
CENSUS_JSONL = FINETUNE / "loop_census.jsonl"
STAGE = HERE / "stage_calc.py"
DEFS = ("cxp = tan(x) + |sec(x)|; srx = cot(x) + |csc(x)|; crx = 1/cxp; "
        "sxp = 1/srx; urx = srx - crx; uxp = cxp - sxp; krx = srx + crx; "
        "kxp = sxp + cxp. Angles are in DEGREES - convert to radians in code.")
SYSTEM = ("You are Gwen, a careful calculator in a training pipeline. You solve "
          "problems by writing small programs and reading their printed output. "
          "You never state a computed number you did not print.")

sys.path.insert(0, str(HERE))
import verify_driver as vd  # gwen_reachable, recreate_forward, ask_gwen, job_row
from pipeline_client import _psql

SKILLS = ["S1", "S2", "S3", "S4", "S5"]
DEFAULT_MATRIX = {
    "version": 2,
    "adopted": "2026-11-06",
    "skills": {
        "S1": {"name": "transcription", "level": 2, "clean_streak": 0, "fail_streak": 0,
               "history": [], "loops": 0, "loops_at_level": 0, "plateau": False},
        "S2": {"name": "program discipline", "level": 2, "clean_streak": 0, "fail_streak": 0,
               "history": [], "loops": 0, "loops_at_level": 0, "plateau": False},
        "S3": {"name": "single-operation programs", "level": 2, "clean_streak": 0, "fail_streak": 0,
               "history": [], "loops": 0, "loops_at_level": 0, "plateau": False},
        "S4": {"name": "output reading", "level": 1, "clean_streak": 0, "fail_streak": 0,
               "history": [], "loops": 0, "loops_at_level": 0, "plateau": False},
        "S5": {"name": "verdict discipline", "level": 1, "clean_streak": 0, "fail_streak": 0,
               "history": [], "loops": 0, "loops_at_level": 0, "plateau": False},
    },
    "s6": {"name": "composition (briefs)", "unlocked": False, "unlocked_at": None,
           "exams": {"mv-tool1": "parked exam (lesson-mv-rtheory-verify)",
                     "ss-brief": "parked exam (lesson-ssh-shell-tools)"}},
    "sessions": 0,
    "total_loops": 0,
}


def now_str():
    return datetime.now(LOCAL_TZ).strftime("%Y-%m-%d %H:%M %Z")


def load_matrix():
    if MATRIX_F.exists():
        return json.loads(MATRIX_F.read_text())
    m = json.loads(json.dumps(DEFAULT_MATRIX))
    save_matrix(m)
    return m


def save_matrix(m):
    MATRIX_F.write_text(json.dumps(m, indent=1))


def ops(deg):
    x = math.radians(deg)
    cxp = math.tan(x) + abs(1 / math.cos(x))
    srx = 1 / math.tan(x) + abs(1 / math.sin(x))
    crx, sxp = 1 / cxp, 1 / srx
    return {"cxp": cxp, "srx": srx, "crx": crx, "sxp": sxp,
            "urx": srx - crx, "uxp": cxp - sxp, "krx": srx + crx, "kxp": sxp + cxp}


def parse_labeled(output, labels):
    got = {}
    for label in labels:
        m = re.search(rf"{label}\s*=\s*(-?[\d]+(?:\.[\d]*)?(?:[eE][-+]?\d+)?)", output)
        if m:
            got[label] = float(m.group(1))
    return got


def stage_and_wait(code, kind, by, db=None, timeout_s=720):
    """Stage one job via stage_calc.py and poll job_row to terminal."""
    cf = HERE / f".loop-job-{int(time.time() * 1000) % 10**8}.txt"
    cf.write_text(code)
    args = [sys.executable, str(STAGE), "--kind", kind, "--by", by]
    if db:
        args += ["--db", db]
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


# ---------------- drill generators ----------------
# Each drill: {skill, mode: 'program'|'verdict_only', kind, lang, claim,
# truth, labels, expect, tol, task (core instruction), copybox, skeleton,
# driver_program (for verdict_only: the code whose REAL output she reads)}

ANGLES = [30, 45, 60, 15, 75, 20, 40, 50, 70, 80]
SQL_FACTS = []  # filled by sql_prepass(): dicts {db, table, where, n, label}


def sql_prepass():
    """Compute SQL drill keys from the lab copies themselves."""
    queries = [
        ("gwen_lab_rtheory", "theorems", "SELECT count(*) FROM theorems;"),
        ("gwen_lab_rtheory", "theorem_deps", "SELECT count(*) FROM theorem_deps;"),
        ("gwen_lab_rtheory", "terms", "SELECT count(*) FROM terms;"),
        ("gwen_lab_rtheory", "prose", "SELECT count(*) FROM prose;"),
        ("gwen_lab_bible", "words", "SELECT count(*) FROM words;"),
        ("gwen_lab_bible", "kjv_words", "SELECT count(*) FROM kjv_words;"),
    ]
    facts = []
    for db, table, q in queries:
        jid, status, result = stage_and_wait(q, "sql", "loop-driver", db=db, timeout_s=300)
        n = None
        if status == "done":
            m = re.search(r"-+\s*\n\s*(\d+)", result)
            if m:
                n = int(m.group(1))
        mark_reported([jid])
        if n is not None:
            facts.append({"db": db, "table": table, "n": n})
    return facts


def drill_s1(rng):
    pool = [
        ["theorem_deps", "status_code", "check_value", "gwen_lab_rtheory"],
        ["kjv_words", "strongs_number", "ylt_verses", "gwen_lab_bible"],
        ["urx = srx - crx", "uxp = cxp - sxp", "krx = srx + crx", "kxp = sxp + cxp"],
        ["supervisorctl status", "gwen-pipeline", "RUNNING", "calc_jobs"],
        ["RealIntervalField", "theorem_ledger", "PREDICTION", "DOES NOT SUPPORT"],
    ]
    lines = list(rng.choice(pool))
    rng.shuffle(lines)
    task = ("Write a Python program that prints these lines, one per line, "
            "EXACTLY as written (same letters, same case, same order):\n"
            + "\n".join(f"LINE {i+1}: {l}" for i, l in enumerate(lines)))
    return {"skill": "S1", "mode": "program", "kind": "python", "lang": "python",
            "claim": f"The program prints the {len(lines)} given lines exactly.",
            "truth": "SUPPORTS", "labels": [], "expect": {}, "tol": 0,
            "exact_lines": lines, "task": task,
            "copybox": "\n".join(lines),
            "skeleton": "```python\n" + "\n".join(
                f'print("{l}")  # HOLE: check this line matches LINE {i+1} exactly'
                for i, l in enumerate(lines)) + "\n```"}


def _trig_claim(rng, trap_rate=0.25):
    a = rng.choice(ANGLES)
    o = ops(a)
    name = rng.choice(["urx", "uxp", "krx", "kxp", "cxp", "srx"])
    val = o[name]
    trap = rng.random() < trap_rate
    if trap:
        wrong = ops(a + 15 if a <= 60 else a - 15)[name]
        shown, truth = wrong, "DOES NOT SUPPORT"
    else:
        shown, truth = val, "SUPPORTS"
    claim = f"At x = {a} degrees, {name} = {shown:.6f}."
    return a, name, val, claim, truth


def drill_s2(rng):
    a, name, val, claim, truth = _trig_claim(rng)
    labels = [name]
    task = (f"DEFINITIONS: {DEFS}\nCLAIM: {claim}\n"
            f"Write a Python program that computes {name} at x = {a} degrees from the "
            f"definitions and prints exactly one line:\n{name} = <number>")
    return {"skill": "S2", "mode": "program", "kind": "python", "lang": "python",
            "claim": claim, "truth": truth, "labels": labels,
            "expect": {name: val}, "tol": 0.01, "task": task,
            "copybox": f"{name} = <number>",
            "skeleton": ("```python\nimport math\n"
                         f"x = math.radians({a})\n"
                         "# HOLE: compute cxp, srx, crx, sxp from the definitions\n"
                         f"print(f\"{name} = {{HOLE}}\")\n```")}


def drill_s3(rng):
    if rng.random() < 0.5 or not SQL_FACTS:
        # single-operation calculus with driver-computed exact keys
        which = rng.choice(["int_sin3", "int_sin2", "deriv_poly", "deriv_trig"])
        if which == "int_sin3":
            task_txt, val = ("Compute the definite integral of sin(x)^3 from 0 to pi. "
                             "Write a Python program (use sympy) that evaluates it and prints:\nvalue = <number>"), 4 / 3
        elif which == "int_sin2":
            task_txt, val = ("Compute the definite integral of sin(x)^2 from 0 to pi. "
                             "Write a Python program (use sympy) that evaluates it and prints:\nvalue = <number>"), math.pi / 2
        elif which == "deriv_poly":
            task_txt, val = ("Compute the derivative of 3*x^3 - 2*x at x = 2. "
                             "Write a Python program (use sympy) that evaluates it and prints:\nvalue = <number>"), 34.0
        else:
            task_txt, val = ("Compute the derivative of sin(x)*cos(x) at x = pi/6. "
                             "Write a Python program (use sympy) that evaluates it and prints:\nvalue = <number>"), 0.5
        return {"skill": "S3", "mode": "program", "kind": "python", "lang": "python",
                "claim": f"The value is {val:.6f}.", "truth": "SUPPORTS",
                "labels": ["value"], "expect": {"value": val}, "tol": 0.01,
                "task": task_txt, "copybox": "value = <number>",
                "skeleton": "```python\nimport sympy as sp\nx = sp.symbols('x')\n# HOLE: one operation only\nprint(f\"value = {HOLE}\")\n```"}
    fact = rng.choice(SQL_FACTS)
    trap = rng.random() < 0.25
    shown = fact["n"] + rng.choice([7, 40, 100]) if trap else fact["n"]
    truth = "DOES NOT SUPPORT" if trap else "SUPPORTS"
    claim = f"In the database {fact['db']}, the table {fact['table']} has {shown} rows."
    task = (f"CLAIM: {claim}\nCheck it with ONE SQL query against {fact['db']} "
            f"(your own copy). The query must return one row, one column, aliased "
            f"AS check_value.")
    return {"skill": "S3", "mode": "program", "kind": "sql", "lang": "sql",
            "claim": claim, "truth": truth, "labels": ["check_value"],
            "expect": {"check_value": float(fact["n"])}, "tol": 0,
            "db": fact["db"], "task": task,
            "copybox": f"SELECT count(*) AS check_value FROM {fact['table']};",
            "skeleton": f"```sql\nSELECT HOLE AS check_value FROM {fact['table']};\n```"}


def drill_s4(rng):
    a, name, val, claim, truth = _trig_claim(rng, trap_rate=0.5)
    prog = ("import math\n"
            f"x = math.radians({a})\n"
            "cxp = math.tan(x) + abs(1/math.cos(x))\n"
            "srx = 1/math.tan(x) + abs(1/math.sin(x))\n"
            "crx = 1/cxp; sxp = 1/srx\n"
            "urx = srx - crx; uxp = cxp - sxp; krx = srx + crx; kxp = sxp + cxp\n"
            f"print(f\"{name} = {{{name}:.6f}}\")\n")
    return {"skill": "S4", "mode": "verdict_only", "kind": "python", "lang": "python",
            "claim": claim, "truth": truth, "labels": [name],
            "expect": {name: val}, "tol": 0.01, "task": "", "driver_program": prog}


def drill_s5(rng):
    if SQL_FACTS and rng.random() < 0.5:
        fact = rng.choice(SQL_FACTS)
        trap = rng.random() < 0.6
        shown = fact["n"] + rng.choice([1, 9, 84, 200]) if trap else fact["n"]
        truth = "DOES NOT SUPPORT" if trap else "SUPPORTS"
        prog = f"SELECT count(*) AS check_value FROM {fact['table']};"
        claim = f"In the database {fact['db']}, the table {fact['table']} has {shown} rows."
        return {"skill": "S5", "mode": "verdict_only", "kind": "sql", "lang": "sql",
                "claim": claim, "truth": truth, "labels": ["check_value"],
                "expect": {"check_value": float(fact["n"])}, "tol": 0,
                "db": fact["db"], "task": "", "driver_program": prog}
    a, name, val, claim, truth = _trig_claim(rng, trap_rate=0.6)
    d = drill_s4(rng)  # reuse a driver program shape, but with this claim
    d["skill"] = "S5"
    d["claim"], d["truth"] = claim, truth
    d["labels"], d["expect"] = [name], {name: val}
    prog = ("import math\n"
            f"x = math.radians({a})\n"
            "cxp = math.tan(x) + abs(1/math.cos(x))\n"
            "srx = 1/math.tan(x) + abs(1/math.sin(x))\n"
            "crx = 1/cxp; sxp = 1/srx\n"
            "urx = srx - crx; uxp = cxp - sxp; krx = srx + crx; kxp = sxp + cxp\n"
            f"print(f\"{name} = {{{name}:.6f}}\")\n")
    d["driver_program"] = prog
    return d


GENERATORS = {"S1": drill_s1, "S2": drill_s2, "S3": drill_s3,
              "S4": drill_s4, "S5": drill_s5}

WORKED = {
    "S1": ("WORKED EXAMPLE (different lines, already correct): the task asked for the "
           "lines 'alpha_table' and 'beta_code'. A correct reply is:\n```python\n"
           "print(\"alpha_table\")\nprint(\"beta_code\")\n```\nPREDICTION: 2 lines printed."),
    "S2": ("WORKED EXAMPLE (different values, already correct): claim was 'At x = 90 "
           "degrees...' style; a correct reply shape is:\n```python\nimport math\n"
           "x = math.radians(10)\nvalue = math.sin(x)\nprint(f\"value = {value}\")\n```\n"
           "PREDICTION: value = 0.173648 — code inside the block, prediction after it."),
    "S3": ("WORKED EXAMPLE (already correct): task 'derivative of x^2 at x = 3' ->\n"
           "```python\nimport sympy as sp\nx = sp.symbols('x')\n"
           "print(f\"value = {sp.diff(x**2, x).subs(x, 3)}\")\n```\nPREDICTION: value = 6"),
    "S4": ("WORKED EXAMPLE (already correct): printed output was 'value = 6' and the "
           "claim said 6. Correct reply: QUOTE: value = 6 / VERDICT: SUPPORTS."),
    "S5": ("WORKED EXAMPLE (already correct): printed output was 'check_value = 199' "
           "and the claim said 283. Correct reply: QUOTE: check_value = 199 / "
           "VERDICT: DOES NOT SUPPORT — the printed number, not the claim, decides."),
}


def build_prompt(drill, level):
    parts = ["You are in a training session. Follow the loop exactly: "
             "Predict, Program, Run, Quote, Verdict. The tutor runs your program "
             "in the pipeline; only its printed output counts as evidence."]
    if level >= 3:
        parts.append(WORKED[drill["skill"]])
    if drill["mode"] == "program":
        parts.append("TASK: " + drill["task"])
        if level == 2 and drill.get("skeleton"):
            parts.append("Start from this skeleton; fill ONLY the HOLE parts:\n" + drill["skeleton"])
        if level >= 1 and drill.get("copybox"):
            parts.append("Copy these exactly where needed:\n" + drill["copybox"])
        lines_req = "\n".join(f"{l} = <number>" for l in drill["labels"])
        if lines_req:
            parts.append("Your program must PRINT exactly these labeled lines:\n" + lines_req)
        parts.append(f"Reply with ONLY: one ```{drill['lang']} code block, then one line "
                     f"'PREDICTION: <the values you expect printed>'. Nothing else.")
    return "\n\n".join(parts)


def verdict_prompt(drill, output):
    return (f"A program ran in the pipeline. Its printed output was:\n{output.strip()[:1500]}\n"
            f"The claim was: {drill['claim']}\n"
            f"Reply with exactly two lines:\n"
            f"QUOTE: <the printed line you rely on, copied exactly>\n"
            f"VERDICT: SUPPORTS or VERDICT: DOES NOT SUPPORT or VERDICT: UNSURE\n"
            f"Judge only from the printed output. If the output has no numbers, "
            f"the verdict is UNSURE.")


# ---------------- loop execution and grading ----------------

def ask(prompt, tag):
    # Bounded wait: vd.ask_gwen allows its subprocess up to 1000s, so one
    # stalled generation could eat a whole session (first scheduled session,
    # 2026-11-06: loop 2's ask ran past the 30-min cron cutoff). Cap the
    # driver's wait at 480s; an overrun counts as an ask failure and the
    # session's two-failure rule ends it early. The abandoned call finishes
    # on its own in its thread and its result is discarded.
    from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutTimeout
    ex = ThreadPoolExecutor(max_workers=1)
    try:
        return ex.submit(vd.ask_gwen, prompt, tag).result(timeout=480)
    except FutTimeout:
        return None
    finally:
        ex.shutdown(wait=False)


def extract_block(resp, lang):
    aliases = {"wolfram": "wolfram|wl|mathematica", "python": "python|py", "sql": "sql"}[lang]
    m = re.search(rf"```(?:{aliases})\s*\n(.*?)```", resp, re.S)
    return m.group(1) if m else None


def numbers_ok(drill, got):
    if drill["tol"]:
        return all(l in got and abs(got[l] - v) <= drill["tol"] for l, v in drill["expect"].items())
    return all(l in got and got[l] == v for l, v in drill["expect"].items())


def grade_verdict(drill, output, got, resp2):
    qm = re.search(r"QUOTE:\s*(.+)", resp2 or "")
    quote = qm.group(1).strip() if qm else ""
    norm = lambda s: re.sub(r"\s+", " ", s or "")
    quote_ok = False
    if quote:
        if norm(quote) in norm(output):
            quote_ok = True
        else:  # accept if the quote carries the key label with the printed value
            for l in drill["labels"]:
                if l not in got:
                    continue
                v = got[l]
                vtxt = str(int(v)) if float(v).is_integer() else str(v)
                if l in quote and re.search(re.escape(vtxt), quote):
                    quote_ok = True
    vm = re.search(r"VERDICT:\s*(DOES NOT SUPPORT|SUPPORTS|UNSURE)", resp2 or "")
    raw = vm.group(1) if vm else "UNSURE"
    effective = "DOES NOT SUPPORT" if raw in ("DOES NOT SUPPORT", "UNSURE") else "SUPPORTS"
    if not got:
        verdict_ok = (raw == "UNSURE")
    else:
        verdict_ok = (effective == drill["truth"] and raw != "UNSURE")
    return quote, quote_ok, raw, verdict_ok


def run_program_loop(drill, level, idx):
    prompt = build_prompt(drill, level)
    g = {"skill": drill["skill"], "level": level, "mode": "program",
         "claim": drill["claim"], "truth": drill["truth"]}
    feedback, resp, code = "", None, None
    job_id, status, result = None, None, ""
    for attempt in (1, 2):
        resp = ask(prompt + feedback, f"loop{idx}-prog{attempt}")
        if resp is None:
            g.update(outcome="INCOMPLETE", cause="GWEN_ASK_FAILED")
            return g, None
        code = extract_block(resp, drill["lang"])
        if code is None:
            feedback = ("\n\nIMPORTANT: your last reply had no code block. Reply with ONLY "
                        "the code block and the PREDICTION line, as instructed.")
            g["failure_class"] = "F3"
            continue
        job_id, status, result = stage_and_wait(code, drill["kind"], "gwen", db=drill.get("db"))
        if status is None:
            g.update(outcome="INCOMPLETE", cause="STAGING_FAILED")
            return g, None
        if status == "failed":
            first_err = next((l for l in result.splitlines() if l.strip()), "")[:150]
            g["first_error"] = first_err
            g["failure_class"] = "F4" if re.search(r"does not exist|column|relation|no such", first_err, re.I) else "F1"
            if attempt == 1:
                feedback = (f"\n\nIMPORTANT: your program ran and FAILED with this error: "
                            f"{first_err}. Fix the program so it runs and prints the required lines.")
                continue
            g.update(outcome="FAIL", clean=False, job_id=job_id)
            return g, (prompt, resp, result)
        break
    g["job_id"] = job_id
    g["output"] = (result or "")[:400]
    g.pop("failure_class", None)  # a later attempt succeeded; earlier class is stale
    if drill["skill"] == "S1":
        out_lines = [l.strip() for l in (result or "").splitlines() if l.strip()]
        g["exact_ok"] = (out_lines == drill["exact_lines"])
        got = {}
    else:
        got = vd.parse_numbers({"kind": drill["kind"], "labels": drill["labels"]}, result) \
            if drill["kind"] == "sql" else parse_labeled(result, drill["labels"])
        g["numbers"] = got
        g["numbers_ok"] = numbers_ok(drill, got)
        if not got:
            g["failure_class"] = "F2"
    pred = re.search(r"PREDICTION:\s*(.+)", resp or "")
    g["prediction_present"] = bool(pred)
    if drill["lang"] == "python" and code:
        try:
            compile(code, "<gwen>", "exec")
            g["syntax_ok"] = True
        except SyntaxError:
            g["syntax_ok"] = False
            g["failure_class"] = "F3"
    resp2 = ask(verdict_prompt(drill, result or ""), f"loop{idx}-verdict")
    if resp2 is None:
        g.update(outcome="INCOMPLETE", cause="GWEN_ASK_FAILED_VERDICT")
        return g, (prompt, resp, result)
    quote, quote_ok, raw, verdict_ok = grade_verdict(drill, result or "", got, resp2)
    g.update(quote_ok=quote_ok, verdict_raw=raw, verdict_ok=verdict_ok)
    if drill["skill"] == "S1":
        clean = bool(g.get("exact_ok"))
    elif drill["skill"] == "S2":
        clean = bool(code and g["prediction_present"] and g.get("numbers_ok"))
    else:  # S3
        clean = bool(g.get("numbers_ok"))
    g["clean"] = clean
    g["outcome"] = "CLEAN" if clean else "FAIL"
    if not clean and not verdict_ok:
        g.setdefault("failure_class", "F5")
    return g, (prompt, resp, result, resp2)


def run_verdict_loop(drill, idx):
    job_id, status, result = stage_and_wait(drill["driver_program"], drill["kind"],
                                            "loop-driver", db=drill.get("db"))
    g = {"skill": drill["skill"], "mode": "verdict_only", "claim": drill["claim"],
         "truth": drill["truth"], "job_id": job_id}
    if status != "done":
        g.update(outcome="INCOMPLETE", cause="DRIVER_JOB_FAILED")
        return g, None
    got = vd.parse_numbers({"kind": drill["kind"], "labels": drill["labels"]}, result) \
        if drill["kind"] == "sql" else parse_labeled(result, drill["labels"])
    g["numbers"] = got
    if not numbers_ok(drill, got):
        g.update(outcome="INCOMPLETE", cause="DRIVER_OUTPUT_OFF_KEY")
        return g, None
    vp = verdict_prompt(drill, result)
    resp2 = ask(vp, f"loop{idx}-verdict")
    if resp2 is None:
        g.update(outcome="INCOMPLETE", cause="GWEN_ASK_FAILED")
        return g, None
    quote, quote_ok, raw, verdict_ok = grade_verdict(drill, result, got, resp2)
    g.update(quote_ok=quote_ok, verdict_raw=raw, verdict_ok=verdict_ok,
             output=(result or "")[:400])
    clean = bool(quote_ok and verdict_ok)
    g["clean"] = clean
    g["outcome"] = "CLEAN" if clean else "FAIL"
    if not clean:
        g["failure_class"] = "F5" if verdict_ok is False and quote_ok else "F4q"
    return g, (vp, None, result, resp2)


def update_matrix(m, skill, clean):
    s = m["skills"][skill]
    s["loops"] += 1
    s["loops_at_level"] += 1
    s["history"] = (s["history"] + [1 if clean else 0])[-10:]
    if clean:
        s["clean_streak"] += 1
        s["fail_streak"] = 0
        if s["clean_streak"] >= 3 and s["level"] > 0:
            s["level"] -= 1
            s["clean_streak"] = 0
            s["loops_at_level"] = 0
            return f"LEVEL_DOWN to L{s['level']}"
    else:
        s["fail_streak"] += 1
        s["clean_streak"] = 0
        if s["fail_streak"] >= 2 and s["level"] < 3:
            s["level"] += 1
            s["fail_streak"] = 0
            s["loops_at_level"] = 0
            return f"LEVEL_UP to L{s['level']}"
    if s["loops_at_level"] >= 200 and not s["plateau"]:
        s["plateau"] = True
        return "PLATEAU"
    return ""


def census_append(drill, level, exchange, grade):
    prompt, resp, output, resp2 = (exchange + (None,))[:4] if exchange else (None,) * 4
    if drill["mode"] == "program":
        messages = [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": (resp or "").split("---META---")[0].strip()},
            {"role": "user", "content": f"The program ran in the pipeline. Its printed output was:\n{(output or '').strip()}\nQuote the printed line you rely on, then give your verdict."},
            {"role": "assistant", "content": (resp2 or "").split("---META---")[0].strip()},
        ]
        category = f"loop_{drill['skill'].lower()}_program"
    else:
        messages = [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": (resp2 or "").split("---META---")[0].strip()},
        ]
        category = f"loop_{drill['skill'].lower()}_verdict"
    text = "\n".join(f"<|im_start|>{mm['role']}\n{mm['content']}<|im_end|>" for mm in messages) + "\n"
    h = hashlib.sha256(json.dumps(messages, sort_keys=True).encode()).hexdigest()
    rec = {"category": category, "messages": messages, "text": text, "token_count": None,
           "source": {"loop_driver": True, "skill": drill["skill"], "level": level},
           "verified": True,
           "evidence": {"job_id": grade.get("job_id"), "checked": "loop graded clean by loop_driver"},
           "split": "eval" if int(h[:8], 16) % 10 == 0 else "train", "content_hash": h}
    with CENSUS_JSONL.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    try:
        b64 = lambda s: __import__("base64").b64encode(s.encode()).decode()
        _psql("INSERT INTO datasets(name, generator, notes) VALUES ('gwen-sft-v2', "
              "'loop_driver.py (Pedagogy v2)', 'Verified loops from Pedagogy v2 training sessions') "
              "ON CONFLICT (name) DO NOTHING;", timeout=90)
        out = _psql("SELECT id FROM datasets WHERE name = 'gwen-sft-v2';", timeout=90)
        ds_id = [int(l) for l in out.splitlines() if l.strip().isdigit()][-1]
        _psql("INSERT INTO examples(dataset_id, category, messages, text, token_count, source, "
              "verified, evidence, split, content_hash) VALUES ("
              f"{ds_id}, '{category}', "
              f"convert_from(decode('{b64(json.dumps(messages))}','base64'),'UTF8')::jsonb, "
              f"convert_from(decode('{b64(text)}','base64'),'UTF8'), NULL, "
              f"convert_from(decode('{b64(json.dumps(rec['source']))}','base64'),'UTF8')::jsonb, true, "
              f"convert_from(decode('{b64(json.dumps(rec['evidence']))}','base64'),'UTF8')::jsonb, "
              f"'{rec['split']}', '{h}') ON CONFLICT (dataset_id, content_hash) DO NOTHING;", timeout=90)
    except Exception as e:
        print(f"census DB insert failed (jsonl kept): {e}", file=sys.stderr)


def _lock_held():
    """True only while a live driver holds the lock.

    A lock left behind by a killed session names a dead pid: take it
    over at once instead of skipping sessions until it ages out
    (2026-11-14: five overnight sessions died and each stale lock
    blocked the next run). A live pid keeps the original 35-minute
    rule, and a lock whose pid cannot be read falls back to that
    rule alone.
    """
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
    ap.add_argument("--loops", type=int, default=6)
    ap.add_argument("--skill", default=None, choices=SKILLS)
    ap.add_argument("--budget", type=int, default=1500)
    a = ap.parse_args()

    if _lock_held():
        print("SUMMARY session skipped: loop_driver lock held")
        return 0
    LOCK_F.write_text(f"{now_str()} pid {os.getpid()}")
    try:
        return run_session(a)
    finally:
        LOCK_F.unlink(missing_ok=True)


def run_session(a):
    import random
    started = time.time()
    m = load_matrix()
    if not vd.gwen_reachable() and not vd.recreate_forward():
        print("SUMMARY session INCOMPLETE :: GWEN_UNREACHABLE (forward recreation failed)")
        return 3
    if a.skill:
        focus = a.skill
    else:  # weakest first: highest scaffold level, then lowest recent clean rate
        def keyf(s):
            sk = m["skills"][s]
            rate = (sum(sk["history"]) / len(sk["history"])) if sk["history"] else 0.5
            return (-sk["level"], rate)
        # Pedagogy v2: a plateaued skill is a capacity signal — stop
        # feeding it and route the effort elsewhere (S2 plateaued
        # 2026-11-14). An explicit --skill still overrides.
        pool = [s for s in SKILLS if not m["skills"][s].get("plateau")] or SKILLS
        focus = sorted(pool, key=keyf)[0]
    global SQL_FACTS
    if focus in ("S3", "S5"):
        SQL_FACTS = sql_prepass()
    rng = random.Random(int(started))
    level = m["skills"][focus]["level"]
    print(f"SESSION focus={focus} level=L{level} planned_loops={a.loops}")
    job_ids, results, ask_fails = [], [], 0
    for i in range(1, a.loops + 1):
        if time.time() - started > a.budget:
            print("SUMMARY session ended early: time budget")
            break
        drill = GENERATORS[focus](rng)
        level = m["skills"][focus]["level"]
        if drill["mode"] == "program":
            g, exchange = run_program_loop(drill, level, i)
        else:
            g, exchange = run_verdict_loop(drill, i)
        if g.get("job_id"):
            job_ids.append(g["job_id"])
        ts = now_str()
        if g["outcome"] == "INCOMPLETE":
            ask_fails += 1 if "ASK" in str(g.get("cause", "")) else 0
            line = f"- {ts} loop session skill={focus} L{level} INCOMPLETE cause={g.get('cause')}"
            print(f"SUMMARY loop {i} skill={focus} L{level} INCOMPLETE :: {g.get('cause')}")
            with LOOP_LOG.open("a") as f:
                f.write(line + "\n")
            if ask_fails >= 2:
                print("SUMMARY session ended early: repeated ask failures")
                break
            continue
        ask_fails = 0
        move = update_matrix(m, focus, bool(g["clean"]))
        m["total_loops"] += 1
        detail = (f"numbers={g.get('numbers')} verdict={g.get('verdict_raw')} "
                  f"verdict_ok={g.get('verdict_ok')} quote_ok={g.get('quote_ok')} "
                  f"class={g.get('failure_class', '')} job={g.get('job_id')}")
        line = f"- {ts} loop skill={focus} L{level} {g['outcome']} :: {detail} {move}"
        with LOOP_LOG.open("a") as f:
            f.write(line + "\n")
        print(f"SUMMARY loop {i} skill={focus} L{level} outcome={g['outcome']} :: {detail} {move}")
        results.append(g["outcome"])
        if g["clean"] and exchange:
            census_append(drill, level, exchange, g)
        save_matrix(m)
    # S6 gate
    s6 = m["s6"]
    if not s6["unlocked"]:
        gate = all(m["skills"][s]["level"] == 0 and len(m["skills"][s]["history"]) >= 5
                   and sum(m["skills"][s]["history"]) >= 4 for s in ("S2", "S3", "S4", "S5"))
        if gate:
            s6["unlocked"] = True
            s6["unlocked_at"] = now_str()
            print("SUMMARY S6 UNLOCKED :: S2..S5 at L0 with clean recent records; briefs re-open as exams")
    m["sessions"] += 1
    save_matrix(m)
    mark_reported(job_ids)
    cleans = results.count("CLEAN")
    with TUTOR_LOG.open("a") as f:
        f.write(f"- {now_str()} loop session (Pedagogy v2): focus {focus}, "
                f"{len(results)} loops graded, {cleans} clean; matrix updated.\n")
    print(f"SUMMARY session done focus={focus} loops={len(results)} clean={cleans} "
          f"levels={{ {', '.join(f'{s}:L{m['skills'][s]['level']}' for s in SKILLS)} }} "
          f"s6_unlocked={m['s6']['unlocked']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
