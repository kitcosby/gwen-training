#!/usr/bin/env python3
"""build_dataset_v2.py — gwen-knowledge-v2 (2026-12-24): the FULL fact
set (v1 networking/sysadmin + the new SQL domain from
facts_data_sql.py, folded into facts_data.FACTS) exported in the same
format and with the same rules as build_dataset.py:
  - facts.jsonl rewritten with every fact (v1 + sql)
  - exports/gwen-knowledge-v2/{train,eval}.jsonl + manifest.json,
    three example formats per fact, content_hash = sha256 of
    json.dumps(messages, sort_keys=True), eval when
    int(hash[:8], 16) % 10 == 0.
As with v1, the SFT examples are NOT loaded into the examples DB —
that step waits on Kit's review.
"""
import hashlib, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from facts_data import FACTS

SYSTEM = ("You are Gwen, a Lampy administrator trainee. Answer questions "
          "about networking, system administration and SQL from your "
          "reference knowledge. Answer directly, with facts you know; "
          "if you do not know, say so instead of guessing.")

SCENARIOS = [
    "You are helping administer the Lampy server and a question comes up. {q}",
    "During a health check of the Lampy stack, you are asked: {q}",
    "A fellow trainee is studying the administrator reference material and asks you: {q}",
    "You are on call for the Lampy machine and need this fact: {q}",
    "While reading a service's logs on the Lampy server, you pause to recall: {q}",
    "Your tutor is checking your reference knowledge. {q}",
]


def examples_for(f):
    term = f["terms"].split(",")[0].strip()
    scen = SCENARIOS[int(hashlib.sha256(f["id"].encode()).hexdigest()[:4], 16)
                     % len(SCENARIOS)]
    variants = [
        ("direct_qa", f["q"]),
        ("scenario_qa", scen.format(q=f["q"])),
        ("define_term", f"Define or explain this term from your administrator "
                        f"reference knowledge: {term}"),
    ]
    out = []
    for fmt, user in variants:
        messages = [{"role": "system", "content": SYSTEM},
                    {"role": "user", "content": user},
                    {"role": "assistant", "content": f["a"]}]
        h = hashlib.sha256(
            json.dumps(messages, sort_keys=True).encode()).hexdigest()
        out.append({"fact_id": f["id"], "format": fmt, "domain": f["domain"],
                    "messages": messages, "content_hash": h,
                    "split": "eval" if int(h[:8], 16) % 10 == 0 else "train"})
    return out


def main():
    with open(HERE / "facts.jsonl", "w") as fh:
        for f in FACTS:
            fh.write(json.dumps(f, ensure_ascii=False) + "\n")

    dest = HERE / "exports" / "gwen-knowledge-v2"
    dest.mkdir(parents=True, exist_ok=True)
    seen, splits = set(), {"train": [], "eval": []}
    by_format, by_domain = {}, {}
    for f in FACTS:
        for ex in examples_for(f):
            if ex["content_hash"] in seen:
                continue
            seen.add(ex["content_hash"])
            splits[ex["split"]].append(ex)
            by_format[ex["format"]] = by_format.get(ex["format"], 0) + 1
            by_domain[ex["domain"]] = by_domain.get(ex["domain"], 0) + 1
    for split, rows in splits.items():
        with open(dest / f"{split}.jsonl", "w") as fh:
            for ex in rows:
                fh.write(json.dumps({"messages": ex["messages"]},
                                    ensure_ascii=False) + "\n")
    counts = {s: sum(1 for _ in open(dest / f"{s}.jsonl"))
              for s in ("train", "eval")}
    by_domain_facts = {}
    for f in FACTS:
        by_domain_facts[f["domain"]] = by_domain_facts.get(f["domain"], 0) + 1
    manifest = {
        "dataset": "gwen-knowledge-v2",
        "built": "2026-12-24",
        "facts": sum(1 for _ in open(HERE / "facts.jsonl")),
        "facts_by_domain": by_domain_facts,
        "splits": counts,
        "examples_total": counts["train"] + counts["eval"],
        "by_format": by_format,
        "by_domain_examples": by_domain,
        "note": "Knowledge Q&A examples generated from manual.knowledge_facts "
                "(v1 networking/sysadmin + v2 SQL domain); NOT loaded into "
                "the examples DB (pending review).",
    }
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
