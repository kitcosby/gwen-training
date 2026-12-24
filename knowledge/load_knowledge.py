#!/usr/bin/env python3
"""load_knowledge.py — apply knowledge_schema.sql and load the
knowledge docs + facts into manual.knowledge_docs /
manual.knowledge_facts in gwen_training, via the standard pipeline
client (jobs staged requested_by='claude', db='gwen_training',
writable=True — the runner permits claude writes to gwen_training).

One invocation = one load attempt. Idempotent: schema DDL is
IF NOT EXISTS and every row insert is an upsert, so re-running after
a partial load converges. If the Lampy route is down, the first job
raises TransportError and this script stops and reports it — it does
not retry-loop.

Usage: python3 load_knowledge.py
"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pipeline"))
sys.path.insert(0, str(HERE))
import pipeline_client
from facts_data import FACTS

_counter = [0]


def dq(text):
    """Dollar-quote a string literal with a tag absent from the text."""
    _counter[0] += 1
    tag = f"$know{_counter[0]}$"
    while tag in text:
        _counter[0] += 1
        tag = f"$know{_counter[0]}$"
    return f"{tag}{text}{tag}"


def run_sql(sql, label):
    r = pipeline_client.run("sql", sql, by="claude", db="gwen_training",
                            writable=True, wait_timeout=600)
    if r["status"] != "done":
        raise RuntimeError(f"{label}: job failed: {r['result'][:300]}")
    return r["result"].strip()


def main():
    docs = json.loads((HERE / "docs_index.json").read_text())
    schema = (HERE / "knowledge_schema.sql").read_text()
    print(run_sql(schema, "schema"))

    facts_by_doc = {}
    for f in FACTS:
        facts_by_doc.setdefault(f["doc"], []).append(f)

    for d in docs:
        body = (HERE / "sources" / d["file"]).read_text(errors="replace")
        stmts = [
            "INSERT INTO manual.knowledge_docs "
            "(doc_id, domain, title, source_name, source_ref, license, body) "
            f"VALUES ({dq(d['doc_id'])}, {dq(d['domain'])}, {dq(d['title'])}, "
            f"{dq(d['source_name'])}, {dq(d['source_ref'])}, "
            f"{dq(d['license'])}, {dq(body)}) "
            "ON CONFLICT (doc_id) DO UPDATE SET domain=EXCLUDED.domain, "
            "title=EXCLUDED.title, source_name=EXCLUDED.source_name, "
            "source_ref=EXCLUDED.source_ref, license=EXCLUDED.license, "
            "body=EXCLUDED.body;"
        ]
        for f in facts_by_doc.get(d["doc_id"], []):
            stmts.append(
                "INSERT INTO manual.knowledge_facts "
                "(fact_id, doc_id, domain, topic, question, answer, "
                "key_terms, support_quote) VALUES "
                f"({dq(f['id'])}, {dq(f['doc'])}, {dq(f['domain'])}, "
                f"{dq(f['topic'])}, {dq(f['q'])}, {dq(f['a'])}, "
                f"{dq(f['terms'])}, {dq(f['quote'])}) "
                "ON CONFLICT (fact_id) DO NOTHING;")
        out = run_sql("\n".join(stmts), d["doc_id"])
        print(f"{d['doc_id']}: ok ({len(facts_by_doc.get(d['doc_id'], []))} facts)")

    counts = run_sql(
        "SELECT 'docs', count(*) FROM manual.knowledge_docs "
        "UNION ALL SELECT 'facts', count(*) FROM manual.knowledge_facts "
        "UNION ALL SELECT 'net_facts', count(*) FROM manual.knowledge_facts "
        "WHERE domain='networking' UNION ALL SELECT 'sys_facts', count(*) "
        "FROM manual.knowledge_facts WHERE domain='sysadmin' "
        "UNION ALL SELECT 'sql_facts', count(*) "
        "FROM manual.knowledge_facts WHERE domain='sql';", "counts")
    print("DB counts:\n" + counts)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except pipeline_client.TransportError as e:
        print(f"LOAD PENDING: transport failed ({e}). Re-run this script "
              f"once the Lampy route recovers: "
              f"python3 {HERE}/load_knowledge.py")
        sys.exit(3)
