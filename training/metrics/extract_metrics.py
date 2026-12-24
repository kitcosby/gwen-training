#!/usr/bin/env python3
"""extract_metrics.py — recompute every figure in METRICS.md from source.

Count-from-source rule (Kit, 2026-12-23): no figure is copied from a
summary or a worker report; each is recomputed here from the append-only
logs, census files, export manifests, and read-only DB queries.

Local sources (always available):
  ~/workspace/gwen/pipeline/verification_ledger.md
  ~/workspace/gwen/training/{manual_log,study_log,loop_log}.md
  ~/workspace/gwen/training/skills_matrix.json, manual_state.json
  ~/workspace/gwen/finetune/{loop_census,study_census}.jsonl
  ~/workspace/gwen/finetune/exports/*/manifest.json
  ~/workspace/gwen/knowledge/facts.jsonl, knowledge/exports/*/manifest.json

Remote sources (read-only, via ~/workspace/lampy-ssh2.sh; if the route is
down the script prints MISSING for those figures instead of estimating):
  gwen_training: manual.tasks/steps/reports, manual.knowledge_docs/facts,
                 datasets, examples
  artifact_ledger: actors, work_memories, personal_memories
  Ollama /api/tags on the distro

Outputs: prints a summary to stdout and writes three CSVs next to this
script: verification_rotations.csv, manual_outcomes_by_era.csv,
study_outcomes_by_kind.csv.
"""
import csv, hashlib, json, re, subprocess, sys
from collections import Counter, defaultdict
from pathlib import Path

HOME = Path.home()
TRAIN = HOME / "workspace/gwen/training"
PIPE = HOME / "workspace/gwen/pipeline"
FT = HOME / "workspace/gwen/finetune"
KNOW = HOME / "workspace/gwen/knowledge"
OUT = Path(__file__).resolve().parent
SSH = str(HOME / "workspace/lampy-ssh2.sh")

def read(path):
    return path.read_bytes().decode("utf-8", "replace")

# ---------------------------------------------------------------- verify
LEDGER_LINE = re.compile(
    r"^- (\d{4}-\d{2}-\d{2}) \d{2}:\d{2} \w+ task (v\d+) \[[^\]]+\]"
    r"(?: student (\w+))? outcome (\w+) — ")
entries = []
for line in read(PIPE / "verification_ledger.md").splitlines():
    m = LEDGER_LINE.match(line)
    if m:
        entries.append({"date": m.group(1), "task": m.group(2),
                        "student": (m.group(3) or "Gwen").lower(),
                        "outcome": m.group(4)})
graded = [e for e in entries if e["outcome"] != "INCOMPLETE"]

# A "pass" = graded entries up to and including a graded v09 (the bank's
# last task). The ledger holds three v09-terminated passes BEFORE the
# Pedagogy-v2 test rotations: 2026-11-03..06 baseline passes, the first
# containing a duplicate graded v01 attempt (10 graded entries). The
# numbered rotations of the pre-registered test start with the first
# pass beginning on/after the v2 adoption date, 2026-11-06 (that pass
# starts 2026-11-06 18:08). This offset is a documented limitation in
# METRICS.md, not a silent choice.
passes, cur = [], []
for e in graded:
    cur.append(e)
    if e["task"] == "v09":
        passes.append(cur); cur = []
numbered = passes[3:]           # rotations 1..20 (closed)
current = cur                   # rotation 21 (in progress)
rot_rows = []
for i, p in enumerate(passes[:3], 1):
    rot_rows.append({"rotation": f"PRE-{i} (pre-v2 baseline)", "graded": len(p),
                     "verified": sum(e["outcome"] == "VERIFIED" for e in p),
                     "start": p[0]["date"], "end": p[-1]["date"]})
for i, p in enumerate(numbered, 1):
    rot_rows.append({"rotation": i, "graded": len(p),
                     "verified": sum(e["outcome"] == "VERIFIED" for e in p),
                     "start": p[0]["date"], "end": p[-1]["date"]})
rot_rows.append({"rotation": "21 (in progress)", "graded": len(current),
                 "verified": sum(e["outcome"] == "VERIFIED" for e in current),
                 "start": current[0]["date"] if current else "",
                 "end": current[-1]["date"] if current else ""})
numbered_all = [e for p in numbered for e in p] + current
per_task_all = {t: sum(1 for e in graded if e["task"] == t and e["outcome"] == "VERIFIED")
                for t in sorted({e["task"] for e in graded})}
per_task_numbered = {t: sum(1 for e in numbered_all if e["task"] == t and e["outcome"] == "VERIFIED")
                     for t in sorted({e["task"] for e in graded})}
per_student_all = Counter(e["student"] for e in graded if e["outcome"] == "VERIFIED")
per_student_numbered = Counter(e["student"] for e in numbered_all if e["outcome"] == "VERIFIED")

# ---------------------------------------------------------------- manual
MAN_LINE = re.compile(
    r"^- (\d{4}-\d{2}-\d{2}) \d{2}:\d{2} .*? manual session task=(\S+)"
    r"(?: student=(\w+))? .*? outcome=(\w+)")
man = []
for line in read(TRAIN / "manual_log.md").splitlines():
    m = MAN_LINE.match(line)
    if m:
        man.append({"date": m.group(1), "task": m.group(2),
                    "student": m.group(3) or "Gwen", "outcome": m.group(4)})
def era(date):  # calendar-date eras, as specified for this dossier
    return ("pre-retool (<2026-12-18)" if date < "2026-12-18" else
            "retool (2026-12-18..20)" if date < "2026-12-21" else
            "ladder (>=2026-12-21)")
man_rows = []
for e in ["pre-retool (<2026-12-18)", "retool (2026-12-18..20)", "ladder (>=2026-12-21)", "ALL"]:
    for s in ["Gwen", "Dee", "ALL"]:
        sub = [r for r in man if (e == "ALL" or era(r["date"]) == e)
               and (s == "ALL" or r["student"] == s)]
        if not sub: continue
        c = Counter(r["outcome"] for r in sub)
        man_rows.append({"era": e, "student": s, "total": len(sub),
                         "clean": c["CLEAN"], "failed": c["FAILED"],
                         "incomplete": c["INCOMPLETE"], "assisted": c["ASSISTED"],
                         "clean_rate_pct": round(100 * c["CLEAN"] / len(sub), 1)})
mstate = json.loads((TRAIN / "manual_state.json").read_text())
retired = {k: v for k, v in mstate.get("retired", {}).items()}

# ---------------------------------------------------------------- study
STU_LINE = re.compile(
    r"^- (\d{4}-\d{2}-\d{2}) .*? study session drafter=(\w+) reporter=(\w+) "
    r"problem=(\S+) .*? outcome=(\w+)")
stu = []
for line in read(TRAIN / "study_log.md").splitlines():
    m = STU_LINE.match(line)
    if m:
        stu.append({"date": m.group(1), "drafter": m.group(2),
                    "reporter": m.group(3), "problem": m.group(4),
                    "outcome": m.group(5)})
def kind(p):
    return "social" if p.startswith("social:") else \
           "self-directed" if p.startswith("self:") else "work"
stu_rows = []
for k in ["work", "social", "self-directed", "ALL"]:
    for o, n in sorted(Counter(r["outcome"] for r in stu
                               if k == "ALL" or kind(r["problem"]) == k).items()):
        stu_rows.append({"kind": k, "outcome": o, "count": n})
work_kinds = Counter(r["problem"].split(":")[0] for r in stu if kind(r["problem"]) == "work")

# ---------------------------------------------------------------- loop era
skills = json.loads((TRAIN / "skills_matrix.json").read_text())
loop_lines = read(TRAIN / "loop_log.md").splitlines()
loop_records = [l for l in loop_lines if " loop skill=" in l]
loop_outcomes = Counter(re.search(r"loop skill=S\d L\d (\w+)", l).group(1)
                        for l in loop_records)
incomplete_sessions = sum(" loop session " in l for l in loop_lines)
plateaus = []
for l in loop_lines:
    if l.rstrip().endswith("PLATEAU"):
        m = re.match(r"- (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) .*? skill=(S\d) (L\d)", l)
        plateaus.append({"date": m.group(1), "skill": m.group(2), "level": m.group(3)})

# ---------------------------------------------------------------- censuses
def census(path):
    rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    hashes = [r.get("content_hash") or
              hashlib.sha256(json.dumps(r.get("messages"), sort_keys=True).encode()).hexdigest()
              for r in rows]
    return {"rows": len(rows), "unique_hashes": len(set(hashes)),
            "by_category": dict(Counter(r.get("category") for r in rows))}
loop_census = census(FT / "loop_census.jsonl")
study_census = census(FT / "study_census.jsonl")

def manifest(path):
    return json.loads(path.read_text()) if path.exists() else None
sft_v1_manifest = manifest(FT / "exports/gwen-sft-v1/manifest.json")
sft_v2_manifest = manifest(FT / "exports/gwen-sft-v2/manifest.json")
know_v1_manifest = manifest(KNOW / "exports/gwen-knowledge-v1/manifest.json")
know_v2_manifest = manifest(KNOW / "exports/gwen-knowledge-v2/manifest.json")
facts = [json.loads(l) for l in (KNOW / "facts.jsonl").read_text().splitlines() if l.strip()]
facts_by_domain = dict(Counter(f["domain"] for f in facts))

# ---------------------------------------------------------------- remote
def psql(db, sql):
    cmd = [SSH, f"/usr/local/pgsql/bin/psql -h 127.0.0.1 -U postgres -d {db} -At -F '|' -c \"{sql}\""]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        lines = [l for l in p.stdout.splitlines()
                 if l and "lampy-ssh2" not in l]
        return lines if p.returncode == 0 else None
    except Exception:
        return None

db = {}
r = psql("gwen_training",
         "SELECT (SELECT count(*) FROM manual.tasks),(SELECT count(*) FROM manual.steps),"
         "(SELECT count(*) FROM manual.reports),(SELECT count(*) FROM manual.knowledge_docs),"
         "(SELECT count(*) FROM manual.knowledge_facts)")
db["manual_counts"] = r[0] if r else "MISSING (transport)"
r = psql("gwen_training",
         "SELECT dataset_id,category,split,count(*) FROM examples "
         "WHERE dataset_id=1 GROUP BY 1,2,3 ORDER BY 2,3")
db["sft_v1_db"] = r if r else "MISSING (transport)"
r = psql("gwen_training", "SELECT count(*) FROM examples WHERE dataset_id=3")
db["sft_v2_db_total"] = r[0] if r else "MISSING (transport)"
r = psql("artifact_ledger",
         "SELECT a.name,(SELECT count(*) FROM work_memories w WHERE w.actor_id=a.id),"
         "(SELECT count(*) FROM personal_memories p WHERE p.actor_id=a.id) "
         "FROM actors a ORDER BY a.id")
db["memories_by_actor"] = r if r else "MISSING (transport)"
try:
    p = subprocess.run([SSH, "curl -s http://localhost:11434/api/tags"],
                       capture_output=True, text=True, timeout=120)
    tags = json.loads(p.stdout)["models"]
    db["ollama"] = [{"name": m["name"], "size_bytes": m["size"],
                     "family": m.get("details", {}).get("family"),
                     "params": m.get("details", {}).get("parameter_size"),
                     "quant": m.get("details", {}).get("quantization_level")}
                    for m in tags]
except Exception:
    db["ollama"] = "MISSING (transport)"

# ---------------------------------------------------------------- outputs
with open(OUT / "verification_rotations.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["rotation", "graded", "verified", "start", "end"])
    w.writeheader(); w.writerows(rot_rows)
with open(OUT / "manual_outcomes_by_era.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["era", "student", "total", "clean", "failed",
                                      "incomplete", "assisted", "clean_rate_pct"])
    w.writeheader(); w.writerows(man_rows)
with open(OUT / "study_outcomes_by_kind.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["kind", "outcome", "count"])
    w.writeheader(); w.writerows(stu_rows)

summary = {
    "verify_entries": len(entries), "verify_graded": len(graded),
    "verify_outcomes": dict(Counter(e["outcome"] for e in entries)),
    "rotations": rot_rows,
    "per_task_verified_all_ledger": per_task_all,
    "per_task_verified_numbered": per_task_numbered,
    "per_student_verified_all_ledger": dict(per_student_all),
    "per_student_verified_numbered": dict(per_student_numbered),
    "manual": man_rows, "retired": retired,
    "study_total": len(stu), "study_by_kind": stu_rows,
    "study_work_problem_kinds": dict(work_kinds),
    "skills_matrix": {"sessions": skills["sessions"], "total_loops": skills["total_loops"],
                      "skills": {k: {"level": v["level"], "loops": v["loops"],
                                     "plateau": v["plateau"]}
                                 for k, v in skills["skills"].items()},
                      "s6_unlocked": skills["s6"]["unlocked"]},
    "loop_log_records": len(loop_records), "loop_log_outcomes": dict(loop_outcomes),
    "loop_incomplete_session_lines": incomplete_sessions, "plateaus": plateaus,
    "loop_census": loop_census, "study_census": study_census,
    "sft_v1_manifest": sft_v1_manifest, "sft_v2_manifest": sft_v2_manifest,
    "knowledge_v1_manifest": know_v1_manifest, "knowledge_v2_manifest": know_v2_manifest,
    "facts_by_domain": facts_by_domain, "db": db,
}
print(json.dumps(summary, indent=1))
