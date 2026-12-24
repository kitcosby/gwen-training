#!/usr/bin/env python3
"""verify_facts.py — check every fact's quote appears (whitespace-
normalized) in its source doc excerpt, and fact ids are unique."""
import re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from facts_data import FACTS

def norm(s):
    return re.sub(r"\s+", " ", s).strip().lower()

docs = {}
idx = __import__("json").loads((HERE / "docs_index.json").read_text())
for d in idx:
    docs[d["doc_id"]] = norm((HERE / "sources" / d["file"]).read_text(errors="replace"))

bad, seen = [], set()
for f in FACTS:
    if f["id"] in seen:
        bad.append((f["id"], "duplicate id"))
    seen.add(f["id"])
    if f["doc"] not in docs:
        bad.append((f["id"], f"unknown doc {f['doc']}"))
    elif norm(f["quote"]) not in docs[f["doc"]]:
        bad.append((f["id"], f"quote not in {f['doc']}: {f['quote'][:80]}"))
print(f"facts: {len(FACTS)}  failures: {len(bad)}")
for fid, why in bad:
    print("FAIL", fid, why)
sys.exit(1 if bad else 0)
