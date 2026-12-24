#!/usr/bin/env python3
"""export_dataset_v2.py — export dataset gwen-sft-v2 from gwen_training
to JSONL ({"messages": [...]} per line) + manifest, under
finetune/exports/gwen-sft-v2/.

Modeled on export_dataset.py (the v1 tool, left untouched), with two
changes: DATASET is gwen-sft-v2, and the route is the direct Lampy
tailnet node (~/workspace/lampy-ssh.sh, root in the distro) instead of
the retired kitco/WSL hop (Kit's 2026-11-12 node migration). The query
runs inside the distro (psycopg, local to the DB); files come back over
stdout between sentinel lines. The eval split is exported separately
and is never part of the training file.
"""
import json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WRAPPER = Path.home() / "workspace/lampy-ssh.sh"
DATASET = "gwen-sft-v2"

DISTRO_SCRIPT = r'''
import json, psycopg
conn = psycopg.connect("host=127.0.0.1 dbname=gwen_training user=postgres")
cur = conn.cursor()
cur.execute("SELECT id FROM datasets WHERE name = %s", ("__DATASET__",))
ds_id = cur.fetchone()[0]
manifest = {"dataset": "__DATASET__", "dataset_id": ds_id, "splits": {}, "by_category": {}}
for split in ("train", "eval"):
    cur.execute("SELECT messages FROM examples WHERE dataset_id = %s AND split = %s ORDER BY id",
                (ds_id, split))
    rows = cur.fetchall()
    manifest["splits"][split] = len(rows)
    print(f"===SPLIT {split}===")
    for (msgs,) in rows:
        print(json.dumps({"messages": msgs}))
cur.execute("SELECT category, count(*) FROM examples WHERE dataset_id = %s GROUP BY 1 ORDER BY 1",
            (ds_id,))
manifest["by_category"] = {c: n for c, n in cur.fetchall()}
print("===MANIFEST===")
print(json.dumps(manifest))
'''


def main():
    script = DISTRO_SCRIPT.replace("__DATASET__", DATASET)
    p = subprocess.run([str(WRAPPER), "python3"],
                       input=script, capture_output=True, text=True, timeout=600)
    if p.returncode != 0:
        print("export failed:", (p.stderr or p.stdout)[:400])
        return 1
    dest = HERE / "exports" / DATASET
    dest.mkdir(parents=True, exist_ok=True)
    sections = {}
    current = None
    for line in p.stdout.splitlines():
        if line.startswith("===SPLIT "):
            current = line.split()[1].rstrip("=")
            sections[current] = []
        elif line.startswith("===MANIFEST==="):
            current = "manifest"
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    for split in ("train", "eval"):
        rows = [l for l in sections.get(split, []) if l.strip()]
        for l in rows:
            json.loads(l)  # validate before writing anything counts as done
        (dest / f"{split}.jsonl").write_text("\n".join(rows) + ("\n" if rows else ""))
        print(f"{split}: {len(rows)} rows -> {dest / (split + '.jsonl')}")
    manifest = json.loads("\n".join(sections["manifest"]))
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print("manifest:", json.dumps(manifest))
    return 0


if __name__ == "__main__":
    sys.exit(main())
