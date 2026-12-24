#!/usr/bin/env python3
"""export_dataset.py — export a dataset version from gwen_training to
JSONL ({"messages": [...]} per line) + manifest, under
finetune/exports/<dataset>/.

The query runs INSIDE the distro (psycopg, local to the DB) and the
files come back over the wrapper's stdout between sentinel lines —
long base64 through the chat transport folds lines and corrupts, so
no bulk data crosses as encoded blobs. The eval split is exported
separately and is never part of the training file.
"""
import json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WRAPPER = Path.home() / "workspace/toetop-ssh-kitco.sh"
DATASET = "gwen-sft-v1"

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
    p = subprocess.run([str(WRAPPER), "wsl -d lampy -u root -- python3"],
                       input=script, capture_output=True, text=True, timeout=600)
    if p.returncode != 0:
        print("export failed:", (p.stderr or p.stdout)[:400])
        return 1
    dest = HERE / "exports" / DATASET
    dest.mkdir(parents=True, exist_ok=True)
    section, buf = None, []
    manifest = None
    for line in p.stdout.splitlines():
        if line.startswith("Warning:"):
            continue
        if line.startswith("===SPLIT "):
            if section:
                (dest / f"{section}.jsonl").write_text("\n".join(buf) + "\n")
            section = line.split()[1].rstrip("=").lower()
            buf = []
        elif line.startswith("===MANIFEST==="):
            if section:
                (dest / f"{section}.jsonl").write_text("\n".join(buf) + "\n")
            section = "manifest"
            buf = []
        elif section:
            buf.append(line)
    if section == "manifest" and buf:
        manifest = json.loads(buf[-1])
        (dest / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print(f"exported to {dest}: {manifest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
