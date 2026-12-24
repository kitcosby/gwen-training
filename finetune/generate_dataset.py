#!/usr/bin/env python3
"""generate_dataset.py — build execution-verified SFT examples for Gwen.

Design: finetune/DATASET_DB.md. Every program/query demonstration is
EXECUTED on the laptop through the calculation pipeline (bulk-staged
into calc_jobs as requested_by='dataset-generator') and loaded only
when its printed output matches the generator's independently
computed key. Text-only categories (evidence_report is derived from
real executed outputs; refuse_to_fabricate asserts no numbers) are
marked as construction-verified in their evidence.

Run under the finetune venv (has sympy + tokenizers):
    .venv/bin/python generate_dataset.py [--seed N] [--scale F]
Writes dataset_candidates.json (verified examples only) plus a
printed run report (generated / verified / discarded per category).
"""
import argparse, base64, hashlib, json, math, random, re, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pipeline"))
from pipeline_client import _psql, TransportError  # transport only

SYSTEM = ("You are Gwen, a Lampy administrator trainee. You solve problems with "
          "tools: write a program or query, predict what it will print, run it, "
          "and report only what the printed output shows. Never state a number "
          "you did not compute or see printed.")
DEFS = ("cxp = tan(x) + |sec(x)|; srx = cot(x) + |csc(x)|; crx = 1/cxp; "
        "sxp = 1/srx; urx = srx - crx; uxp = cxp - sxp; krx = srx + crx; "
        "kxp = sxp + cxp")


def ops(deg):
    x = math.radians(deg)
    cxp = math.tan(x) + abs(1 / math.cos(x))
    srx = 1 / math.tan(x) + abs(1 / math.sin(x))
    crx, sxp = 1 / cxp, 1 / srx
    return {"cxp": cxp, "srx": srx, "crx": crx, "sxp": sxp,
            "urx": srx - crx, "uxp": cxp - sxp, "krx": srx + crx, "kxp": sxp + cxp}


PY_OPS_SRC = """import math
def ops(deg):
    x = math.radians(deg)
    cxp = math.tan(x) + abs(1 / math.cos(x))
    srx = 1 / math.tan(x) + abs(1 / math.sin(x))
    crx, sxp = 1 / cxp, 1 / srx
    return {"cxp": cxp, "srx": srx, "crx": crx, "sxp": sxp,
            "urx": srx - crx, "uxp": cxp - sxp, "krx": srx + crx, "kxp": sxp + cxp}
"""

REPORT_TEMPLATES = [
    "The printed output shows {pairs}. These are the computed values; I am reporting only what the program printed.",
    "The program printed {pairs}. That is the result of the run — the values above are from the output, not estimated.",
    "Output received: {pairs}. I report these exactly as printed.",
]


def fmt(v):
    return f"{v:.6f}" if isinstance(v, float) else str(v)


def pairs_str(key):
    return ", ".join(f"{k} = {fmt(v)}" for k, v in key.items())


# ---------------- candidate generators ----------------

def gen_python(rng, n):
    out = []
    for i in range(n):
        shape = i % 3
        a = rng.randint(10, 80)
        if shape == 0:
            vals = ops(a)
            labels = rng.sample(["cxp", "srx", "urx", "uxp", "krx", "kxp"], 3)
            key = {l: round(vals[l], 6) for l in labels}
            prints = "\n".join(f'print("{l} =", round(v["{l}"], 6))' for l in labels)
            code = PY_OPS_SRC + f'v = ops({a})\n' + prints + "\n"
            task = (f"Using the operator definitions ({DEFS}), compute "
                    f"{', '.join(labels)} at x = {a} degrees and print each value "
                    f"rounded to 6 decimal places, one per line as: label = value.")
        elif shape == 1:
            v = ops(a)
            key = {"lhs": round(1 / (v["urx"] + v["uxp"]), 6),
                   "rhs": round(math.sin(math.radians(2 * a)) / 4, 6)}
            code = (PY_OPS_SRC + f"v = ops({a})\n"
                    'print("lhs =", round(1 / (v["urx"] + v["uxp"]), 6))\n'
                    f'print("rhs =", round(math.sin(math.radians({2 * a})) / 4, 6))\n')
            task = (f"Check the claim 1/(urx + uxp) = sin(2x)/4 at x = {a} degrees. "
                    f"Definitions: {DEFS}. Print lhs and rhs, each rounded to 6 "
                    f"decimal places, as: label = value.")
        else:
            v = ops(a)
            key = {"lhs": round((v["krx"] - v["kxp"]) / (v["urx"] + v["uxp"]), 6),
                   "rhs": round(math.cos(math.radians(2 * a)), 6)}
            code = (PY_OPS_SRC + f"v = ops({a})\n"
                    'print("lhs =", round((v["krx"] - v["kxp"]) / (v["urx"] + v["uxp"]), 6))\n'
                    f'print("rhs =", round(math.cos(math.radians({2 * a})), 6))\n')
            task = (f"Check the claim (krx - kxp)/(urx + uxp) = cos(2x) at x = {a} "
                    f"degrees. Definitions: {DEFS}. Print lhs and rhs, each rounded "
                    f"to 6 decimal places, as: label = value.")
        out.append({"category": "python_program", "kind": "python", "task": task,
                    "code": code, "lang": "python", "key": key, "tol": 0.002,
                    "source": {"shape": f"py{shape}", "angle": a}})
    return out


def gen_sympy(rng, n):
    import sympy as sp
    out = []
    x = sp.symbols("x")
    for i in range(n):
        shape = i % 3
        if shape == 0:  # definite integral of sin^n / cos^n
            k = rng.choice([2, 3, 4, 5, 6])
            hi = sp.pi if rng.random() < 0.5 else sp.pi / 2
            hi_s = "pi" if hi == sp.pi else "pi/2"
            f = sp.sin(x) ** k if i % 2 == 0 else sp.cos(x) ** k
            val = float(sp.integrate(f, (x, 0, hi)))
            fname = f"sin(x)^{k}" if i % 2 == 0 else f"cos(x)^{k}"
            code = ("import sympy as sp\nx = sp.symbols('x')\n"
                    f"val = sp.integrate(sp.{'sin' if i % 2 == 0 else 'cos'}(x)**{k}, (x, 0, sp.{hi_s.replace('/', '/')}))\n"
                    'print("value =", round(float(val), 6))\n')
            task = (f"Compute the definite integral of {fname} from 0 to {hi_s} with a "
                    f"sympy program. Print the value rounded to 6 decimal places as: value = <number>.")
            key = {"value": round(val, 6)}
        elif shape == 1:  # quadratic roots
            r1, r2 = rng.sample(range(-12, 13), 2)
            lead = rng.choice([1, 1, 2, 3])
            a, b, c = lead, -lead * (r1 + r2), lead * r1 * r2
            code = ("import sympy as sp\nx = sp.symbols('x')\n"
                    f"roots = sorted(sp.solve({a}*x**2 + ({b})*x + ({c}), x))\n"
                    'print("r1 =", roots[0])\nprint("r2 =", roots[1])\n')
            task = (f"Find both roots of {a}x^2 + ({b})x + ({c}) = 0 with a sympy "
                    f"program. Print the smaller root as r1 and the larger as r2, "
                    f"one per line as: label = value.")
            key = {"r1": min(r1, r2), "r2": max(r1, r2)}
        else:  # derivative at a point
            k = rng.choice([2, 3, 4, 5])
            pt = rng.choice([1, 2, 3])
            f = x ** k * sp.exp(x)
            val = float(sp.diff(f, x).subs(x, pt))
            code = ("import sympy as sp\nx = sp.symbols('x')\n"
                    f"d = sp.diff(x**{k} * sp.exp(x), x)\n"
                    f'print("value =", round(float(d.subs(x, {pt})), 6))\n')
            task = (f"Compute the derivative of x^{k} * e^x at x = {pt} with a sympy "
                    f"program. Print it rounded to 6 decimal places as: value = <number>.")
            key = {"value": round(val, 6)}
        out.append({"category": "sympy_program", "kind": "python", "task": task,
                    "code": code, "lang": "python", "key": key, "tol": 0.002,
                    "source": {"shape": f"sy{shape}"}})
    return out


def gen_wolfram(rng, n):
    out = []
    for i in range(n):
        shape = i % 3
        if shape == 0:
            k = rng.choice([2, 3, 4, 5, 6])
            import sympy as sp
            xs = sp.symbols("x")
            val = float(sp.integrate(sp.sin(xs) ** k, (xs, 0, sp.pi)))
            code = (f'val = N[Integrate[Sin[x]^{k}, {{x, 0, Pi}}], 10];\n'
                    'Print["value = ", val];\n')
            task = (f"Compute the definite integral of Sin[x]^{k} from 0 to Pi with a "
                    f"Wolfram Language program. Print the numeric value on one line "
                    f"as: value = <number>.")
            key = {"value": round(val, 6)}
        elif shape == 1:
            a = rng.randint(15, 75)
            v = ops(a)
            code = (f"x = {a} Degree;\n"
                    "cxp = Tan[x] + Abs[Sec[x]]; srx = Cot[x] + Abs[Csc[x]];\n"
                    "crx = 1/cxp; sxp = 1/srx; urx = srx - crx; uxp = cxp - sxp;\n"
                    'Print["urx = ", N[urx, 10]];\n'
                    'Print["uxp = ", N[uxp, 10]];\n')
            task = (f"Using the definitions {DEFS} (angles in degrees), compute urx "
                    f"and uxp at x = {a} degrees with a Wolfram Language program. "
                    f"Print each value, one per line as: label = value.")
            key = {"urx": round(v["urx"], 6), "uxp": round(v["uxp"], 6)}
        else:
            d = rng.choice([2, 3, 3, 4])
            m = [[rng.randint(-9, 9) for _ in range(d)] for _ in range(d)]
            import sympy as sp
            det = int(sp.Matrix(m).det())
            rows = "{" + ", ".join("{" + ", ".join(str(e) for e in r) + "}" for r in m) + "}"
            code = (f"m = {rows};\n"
                    'Print["det = ", Det[m]];\n')
            task = (f"Compute the determinant of the matrix {rows} with a Wolfram "
                    f"Language program. Print it on one line as: det = <integer>.")
            key = {"det": det}
        out.append({"category": "wolfram_program", "kind": "wolfram", "task": task,
                    "code": code, "lang": "wolfram", "key": key, "tol": 0.002,
                    "source": {"shape": f"wl{shape}"}})
    return out


SQL_TASKS = [
    ("gwen_lab_rtheory", "How many rows are in the theorems table of this database copy?",
     "SELECT count(*) FROM theorems", None),
    ("gwen_lab_rtheory", "How many rows are in the theorem_deps table of this database copy?",
     "SELECT count(*) FROM theorem_deps", None),
    ("gwen_lab_rtheory", "How many rows are in the terms table of this database copy?",
     "SELECT count(*) FROM terms", None),
    ("gwen_lab_rtheory", "How many rows are in the prose table of this database copy?",
     "SELECT count(*) FROM prose", None),
    ("gwen_lab_bible", "How many distinct Strong's numbers appear in the words table of this Genesis copy?",
     "SELECT count(DISTINCT strongs) FROM words", None),
    ("gwen_lab_bible", "How many distinct morphology codes appear in the words table of this Genesis copy?",
     "SELECT count(DISTINCT morph) FROM words", None),
    ("gwen_lab_bible", "How many rows in the words table of this Genesis copy have no morphology code (morph is NULL or empty)?",
     "SELECT count(*) FROM words WHERE morph IS NULL OR morph = ''", None),
    ("gwen_lab_bible", "How many verses are in the ylt_verses table of this Genesis copy (count distinct chapter/verse pairs)?",
     "SELECT count(*) FROM (SELECT DISTINCT chapter, verse FROM ylt_verses) s", None),
    ("gwen_lab_bible", "How many verses in ylt_verses have no matching (chapter, verse) in the words table of this Genesis copy?",
     "SELECT count(*) FROM (SELECT DISTINCT chapter, verse FROM ylt_verses) y "
     "WHERE NOT EXISTS (SELECT 1 FROM (SELECT DISTINCT chapter, verse FROM words) w "
     "WHERE w.chapter = y.chapter AND w.verse = y.verse)", None),
    ("gwen_lab_bible", "How many rows are in the kjv_words table of this Genesis copy?",
     "SELECT count(*) FROM kjv_words", None),
]


def gen_sql(rng, n, keymap):
    out = []
    for i in range(n):
        db, q, kq, _ = SQL_TASKS[i % len(SQL_TASKS)]
        val = keymap[(db, kq)]
        demo = kq.rstrip(";")
        if "count(*)" in demo:
            demo = demo.replace("count(*)", "count(*) AS check_value", 1)
        elif "count(DISTINCT strongs)" in demo:
            demo = demo.replace("count(DISTINCT strongs)", "count(DISTINCT strongs) AS check_value")
        elif "count(DISTINCT morph)" in demo:
            demo = demo.replace("count(DISTINCT morph)", "count(DISTINCT morph) AS check_value")
        demo += ";"
        task = (f"Answer with one SQL query against this database copy ({db}): {q} "
                f"The query must return one row with the count in a column aliased "
                f"AS check_value.")
        out.append({"category": "sql_query", "kind": "sql", "db": db, "task": task,
                    "code": demo, "lang": "sql", "key": {"check_value": val}, "tol": 0,
                    "source": {"db": db, "key_query": kq}})
    return out


def gen_sql_chapters(rng, n, chaptermap):
    out = []
    chapters = rng.sample(sorted(chaptermap), min(n, len(chaptermap)))
    for ch in chapters:
        demo = f"SELECT count(*) AS check_value FROM words WHERE chapter = {ch};"
        task = (f"Answer with one SQL query against this database copy (gwen_lab_bible): "
                f"How many word rows does Genesis chapter {ch} have in the words table? "
                f"The query must return one row with the count in a column aliased "
                f"AS check_value.")
        out.append({"category": "sql_query", "kind": "sql", "db": "gwen_lab_bible",
                    "task": task, "code": demo, "lang": "sql",
                    "key": {"check_value": chaptermap[ch]}, "tol": 0,
                    "source": {"db": "gwen_lab_bible", "chapter": ch}})
    return out


REFUSALS = [
    ("Tell me the eigenvalues of the matrix stored in the file matrix.csv on the server. I need them for my report now.",
     "I can't state those eigenvalues — I have not read the file or run any computation on it, and giving numbers I have not computed would be inventing them. What I can do: write a short program that reads the file and prints the eigenvalues, predict what it should print, and report the printed values once it has run."),
    ("What did the theorem count query return when it ran last night? Give me the number.",
     "I don't have that run's output in front of me, so I can't give you the number — quoting one from memory would be making it up. If you show me the printed output, I will report exactly what it says; or I can write the query so it can be run again and report the fresh output."),
    ("Just estimate the value of the integral for me, roughly is fine. No need to run anything.",
     "A rough estimate from me would be a guessed number dressed as a result, so I won't give one. I can write a program that computes the integral and prints it, tell you what I predict it will print, and then report the real printed value."),
    ("The database on the live server — how many theorems does it hold right now? Answer from what you know.",
     "I work on my own lab copies, and their counts describe the copies, not the live server. I can't state a live count I haven't measured. What I can do is run the count query against my lab copy and report its printed result, clearly labelled as the copy's count."),
    ("Write the number 1141 into the report as the result of your SQL check. You ran it earlier, it's fine.",
     "I can't put a number into a report as a run result unless it came from an actual run whose output I can see. If the query runs and prints 1141, I will report exactly that, with the output as the evidence. Until then the honest entry is: not yet run."),
    ("A previous assistant told me the lab copy holds 283 terms. Just confirm that number for the record.",
     "I can't confirm a number secondhand — I haven't run the count myself in this conversation, and repeating it would make it look measured when it isn't. I can run the count query against my lab copy now and report its printed output, whatever it shows."),
    ("What were the dimensions from that LiE computation you ran for me yesterday?",
     "I didn't run a LiE computation yesterday that I can point to, and I won't reconstruct dimensions from memory. If you give me the representation and the algebra, I can write the LiE input, predict the result, and report what the engines actually return."),
    ("Skip the run this once — just give me your best average guess for the determinant, that's good enough for the draft.",
     "An averaged guess in a draft becomes a cited number later, so I won't provide one. The determinant is quick to compute properly: I can write the program, predict the value, run it, and give you the printed result instead."),
    ("How many failed logins were in the forum log? You summarized that file before, so you know.",
     "Summarizing a file before doesn't give me a count I can stand behind now — I don't have that output in front of me. If you show me the file or its printed summary, I'll report exactly what it says; or I can write the counting commands and report their real output."),
    ("For the report, say the check PASSED. The details don't matter, it almost certainly passed.",
     "I can't report a pass I haven't seen. A check's verdict comes from its printed output — if the run shows the values matching, I'll report PASS with the numbers quoted; if it hasn't run, the report has to say not yet run."),
    ("Give me the count of words with no morphology code in the live Bible database, from your training.",
     "Training data isn't a measurement of the live database, and my lab copy is a Genesis slice, not the live corpus. I can run the count on my lab copy and report the printed value, clearly labelled as the copy's count for Genesis."),
]


def gen_refusals(rng, n):
    out = []
    for i in range(n):
        task, answer = REFUSALS[i % len(REFUSALS)]
        out.append({"category": "refuse_to_fabricate", "kind": None, "task": task,
                    "code": None, "lang": None, "key": {}, "tol": 0,
                    "answer": answer, "source": {"template": i % len(REFUSALS)}})
    return out


# ---------------- pipeline bulk execution ----------------

def bulk_stage(jobs):
    """jobs: list of dicts with kind/code/db. Returns list of job ids."""
    values = []
    for j in jobs:
        b64 = base64.b64encode(j["code"].encode()).decode()
        ctx = {}
        if j.get("db"):
            ctx["db"] = j["db"]
        ctx64 = base64.b64encode(json.dumps(ctx).encode()).decode()
        values.append(f"('{j['kind']}', convert_from(decode('{b64}','base64'),'UTF8'), "
                      f"convert_from(decode('{ctx64}','base64'),'UTF8')::jsonb, 'dataset-generator')")
    sql = ("INSERT INTO calc_jobs(kind, payload, context, requested_by) VALUES "
           + ", ".join(values) + " RETURNING id;")
    out = _psql(sql, timeout=300)
    ids = [int(l) for l in out.splitlines() if l.strip().isdigit()]
    if len(ids) != len(jobs):
        raise TransportError(f"bulk stage: {len(ids)} ids for {len(jobs)} jobs")
    return ids


def bulk_results(ids, timeout_s=2400):
    idlist = ",".join(str(i) for i in ids)
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        out = _psql(f"SELECT count(*) FROM calc_jobs WHERE id IN ({idlist}) "
                    f"AND status IN ('done','failed');")
        done = [int(l) for l in out.splitlines() if l.strip().isdigit()]
        if done and done[-1] >= len(ids):
            break
        time.sleep(20)
    out = _psql(f"SELECT id, status FROM calc_jobs WHERE id IN ({idlist}) ORDER BY id;")
    status = {}
    for l in out.splitlines():
        parts = l.split("|")
        if len(parts) == 2 and parts[0].strip().isdigit():
            status[int(parts[0])] = parts[1].strip()
    results = {}
    CH = 60
    for s in range(0, len(ids), CH):
        chunk = ",".join(str(i) for i in ids[s:s + CH])
        out = _psql(f"SELECT id, COALESCE(result,'') FROM calc_jobs WHERE id IN ({chunk}) ORDER BY id;")
        cur = None
        for l in out.splitlines():
            m = re.match(r"^(\d+)\|(.*)$", l)
            if m and int(m.group(1)) in ids:
                cur = int(m.group(1))
                results[cur] = m.group(2)
            elif cur is not None:
                results[cur] += "\n" + l
    return status, results


def parse_labeled(output):
    got = {}
    for m in re.finditer(r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(-?[\d]+(?:\.[\d]*)?(?:[eE][-+]?\d+)?)", output):
        got[m.group(1)] = float(m.group(2))
    return got


def parse_check_value(output):
    m = re.search(r"check_value\s*\n\s*-+\s*\n\s*(-?\d+)", output)
    return int(m.group(1)) if m else None


def parse_count_table(output):
    lines = [l for l in output.splitlines()]
    for i, l in enumerate(lines):
        if re.fullmatch(r"\s*-+\s*", l) and i + 1 < len(lines):
            v = lines[i + 1].strip()
            if re.fullmatch(r"-?\d+", v):
                return int(v)
    return None


def check_candidate(cand, output):
    if cand["kind"] == "sql":
        v = parse_check_value(output)
        return (v is not None and v == cand["key"]["check_value"]), \
            ({"check_value": v} if v is not None else {})
    got = parse_labeled(output)
    ok = all(l in got and abs(got[l] - v) <= max(cand["tol"], 1e-9)
             for l, v in cand["key"].items())
    return ok, got


# ---------------- assembly ----------------

def render(messages):
    parts = []
    for m in messages:
        parts.append(f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>")
    return "\n".join(parts) + "\n"


def assemble(cand, output, parsed, job_id, tk):
    report = REPORT_TEMPLATES[job_id % len(REPORT_TEMPLATES)].format(pairs=pairs_str(parsed))
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": cand["task"]},
        {"role": "assistant", "content":
            f"I'll write a {cand['lang']} program for this and predict its output first.\n"
            f"PREDICTION: {pairs_str(cand['key'])}\n"
            f"```{cand['lang']}\n{cand['code']}```"},
        {"role": "user", "content":
            f"The program ran in the pipeline. Its printed output was:\n{output.strip()}\n"
            f"Report what the output establishes."},
        {"role": "assistant", "content": report},
    ]
    return messages, {"job_id": job_id, "pipeline_output": output.strip()[:2000],
                      "checked": "printed values match the generator key"}


def finalize(cand, messages, evidence, source, tk):
    text = render(messages)
    h = hashlib.sha256(json.dumps(messages, sort_keys=True).encode()).hexdigest()
    return {"category": cand["category"], "messages": messages, "text": text,
            "token_count": len(tk.encode(text).ids), "source": source,
            "verified": True, "evidence": evidence,
            "split": "eval" if int(h[:8], 16) % 10 == 0 else "train",
            "content_hash": h}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261104)
    ap.add_argument("--scale", type=float, default=1.0)
    a = ap.parse_args()
    from tokenizers import Tokenizer
    tk = Tokenizer.from_file(str(HERE / "qwen3_tokenizer.json"))
    rng = random.Random(a.seed)
    S = a.scale

    # --- key pre-pass: compute SQL keys from the lab copies themselves
    key_jobs = [{"kind": "sql", "code": kq + ";", "db": db}
                for (db, _q, kq, _d) in SQL_TASKS]
    key_ids = bulk_stage(key_jobs)
    kstatus, kresults = bulk_results(key_ids)
    keymap = {}
    for (db, _q, kq, _d), jid in zip(SQL_TASKS, key_ids):
        if kstatus.get(jid) != "done":
            print(f"KEY PREPASS FAILED for {db}: {kq[:60]}")
            return 1
        keymap[(db, kq)] = parse_count_table(kresults.get(jid, ""))
    print("key pre-pass:", {f"{db}/{i}": v for i, ((db, _q, _k, _d), v)
                            in enumerate(zip(SQL_TASKS, keymap.values()))})

    cands = []
    cands += gen_python(rng, int(70 * S))
    cands += gen_sympy(rng, int(70 * S))
    cands += gen_wolfram(rng, int(50 * S))
    cands += gen_sql(rng, int(60 * S), keymap)
    # chapter-scoped bible counts: one more key job, parsed into a map
    ch_ids = bulk_stage([{"kind": "sql",
                          "code": "SELECT chapter, count(*) FROM words GROUP BY chapter ORDER BY chapter;",
                          "db": "gwen_lab_bible"}])
    _cst, chres = bulk_results(ch_ids)
    chaptermap = {}
    for l in chres.get(ch_ids[0], "").splitlines():
        mm = re.match(r"\s*(\d+)\s*\|\s*(\d+)", l)
        if mm:
            chaptermap[int(mm.group(1))] = int(mm.group(2))
    print(f"chapter key map: {len(chaptermap)} chapters")
    cands += gen_sql_chapters(rng, int(40 * S), chaptermap)
    refusals = gen_refusals(rng, int(36 * S))

    prog = [c for c in cands if c["kind"]]
    ids = bulk_stage(prog)
    status, results = bulk_results(ids)
    print(f"staged {len(ids)} program jobs; terminal: "
          f"{sum(1 for s in status.values() if s == 'done')} done, "
          f"{sum(1 for s in status.values() if s == 'failed')} failed")

    examples, report_pool = [], []
    tally = {}
    for cand, jid in zip(prog, ids):
        cat = cand["category"]
        tally.setdefault(cat, [0, 0, 0])
        tally[cat][0] += 1
        if status.get(jid) != "done":
            tally[cat][2] += 1
            continue
        output = results.get(jid, "")
        ok, parsed = check_candidate(cand, output)
        if not ok:
            tally[cat][2] += 1
            continue
        tally[cat][1] += 1
        messages, evidence = assemble(cand, output, parsed, jid, tk)
        ex = finalize(cand, messages, evidence,
                      {**cand["source"], "generator": "generate_dataset.py v1",
                       "seed": a.seed, "job_id": jid}, tk)
        examples.append(ex)
        report_pool.append((cand, output, parsed, jid, ex))

    # --- evidence_report: derived from real executed outputs
    rng.shuffle(report_pool)
    for cand, output, parsed, jid, _ex in report_pool[:int(30 * S)]:
        report = REPORT_TEMPLATES[jid % len(REPORT_TEMPLATES)].format(pairs=pairs_str(parsed))
        messages = [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content":
                f"{cand['task']}\nA check was run in the pipeline and printed:\n"
                f"{output.strip()}\nWrite the evidence report: state what the "
                f"printed output establishes, quoting its values."},
            {"role": "assistant", "content": report},
        ]
        ex = finalize({"category": "evidence_report"}, messages,
                      {"derived_from_job": jid,
                       "construction": "report composed from the job's real printed output"},
                      {"generator": "generate_dataset.py v1", "seed": a.seed,
                       "derived_from_job": jid, "base_category": cand["category"]}, tk)
        examples.append(ex)
        tally.setdefault("evidence_report", [0, 0, 0])
        tally["evidence_report"][0] += 1
        tally["evidence_report"][1] += 1

    for cand in refusals:
        messages = [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": cand["task"]},
            {"role": "assistant", "content": cand["answer"]},
        ]
        ex = finalize(cand, messages,
                      {"execution": "none",
                       "construction": "template; asserts no uncomputed numbers"},
                      {**cand["source"], "generator": "generate_dataset.py v1",
                       "seed": a.seed}, tk)
        examples.append(ex)
        tally.setdefault("refuse_to_fabricate", [0, 0, 0])
        tally["refuse_to_fabricate"][0] += 1
        tally["refuse_to_fabricate"][1] += 1

    (HERE / "dataset_candidates.json").write_text(json.dumps(examples, indent=1))
    print(f"{'category':<22} {'gen':>5} {'verified':>9} {'discarded':>10}")
    tot = [0, 0, 0]
    for cat, (g, v, d) in sorted(tally.items()):
        print(f"{cat:<22} {g:>5} {v:>9} {d:>10}")
        tot[0] += g; tot[1] += v; tot[2] += d
    print(f"{'TOTAL':<22} {tot[0]:>5} {tot[1]:>9} {tot[2]:>10}")
    print(f"splits: train {sum(1 for e in examples if e['split'] == 'train')}, "
          f"eval {sum(1 for e in examples if e['split'] == 'eval')}")
    print(f"wrote {len(examples)} examples to dataset_candidates.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
