#!/usr/bin/env python3
"""load_dataset.py — idempotent load of dataset_candidates.json into
gwen_training.examples under the dataset name 'gwen-sft-v1'.
Re-running inserts nothing twice (UNIQUE (dataset_id, content_hash)).
Eval rows are frozen at first load: this loader never updates a row.
"""
import base64, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pipeline"))
from pipeline_client import _psql

DATASET = "gwen-sft-v1"


def b64(s):
    return base64.b64encode(s.encode()).decode()


def main():
    path = HERE / "dataset_candidates.json"
    examples = json.loads(path.read_text())
    _psql(f"INSERT INTO datasets(name, generator, notes) VALUES "
          f"('{DATASET}', 'generate_dataset.py v1', "
          f"'First execution-verified SFT batch; see DATASET_DB.md') "
          f"ON CONFLICT (name) DO NOTHING;")
    out = _psql(f"SELECT id FROM datasets WHERE name = '{DATASET}';")
    ds_id = [int(l) for l in out.splitlines() if l.strip().isdigit()][-1]
    before = _psql(f"SELECT count(*) FROM examples WHERE dataset_id = {ds_id};")
    before = [int(l) for l in before.splitlines() if l.strip().isdigit()][-1]

    stmts = []
    for e in examples:
        stmts.append(
            "INSERT INTO examples(dataset_id, category, messages, text, token_count,"
            " source, verified, evidence, split, content_hash) VALUES ("
            f"{ds_id}, '{e['category']}', "
            f"convert_from(decode('{b64(json.dumps(e['messages']))}','base64'),'UTF8')::jsonb, "
            f"convert_from(decode('{b64(e['text'])}','base64'),'UTF8'), "
            f"{e['token_count']}, "
            f"convert_from(decode('{b64(json.dumps(e['source']))}','base64'),'UTF8')::jsonb, "
            f"true, "
            f"convert_from(decode('{b64(json.dumps(e['evidence']))}','base64'),'UTF8')::jsonb, "
            f"'{e['split']}', '{e['content_hash']}') "
            f"ON CONFLICT (dataset_id, content_hash) DO NOTHING;")
    for s in range(0, len(stmts), 60):
        _psql("\n".join(stmts[s:s + 60]), timeout=300)
    after = _psql(f"SELECT count(*) FROM examples WHERE dataset_id = {ds_id};")
    after = [int(l) for l in after.splitlines() if l.strip().isdigit()][-1]
    print(f"dataset {DATASET} (id {ds_id}): {before} -> {after} examples "
          f"({after - before} newly inserted of {len(examples)} candidates)")
    out = _psql(f"SELECT category, split, count(*) FROM examples "
                 f"WHERE dataset_id = {ds_id} GROUP BY 1, 2 ORDER BY 1, 2;")
    for l in out.splitlines():
        if l.strip():
            print(" ", l)
    return 0


if __name__ == "__main__":
    sys.exit(main())
