#!/usr/bin/env python3
"""calc_results.py — read pipeline results from the queue.

Usage:
    calc_results.py                 # finished, not-yet-reported jobs
    calc_results.py --all           # last 20 finished jobs regardless
    calc_results.py --status        # queue counts + oldest staged age
    calc_results.py --mark 1,2,3    # mark job ids as reported

Reads gwen_training.calc_jobs on the Lampy PostgreSQL via
pipeline_client's transport (the direct lampy node since 2026-11-12).
Output is plain text blocks, one per job: id, kind, status,
requested_by, seconds, then the stored result (first 2000 chars).

Since 2026-11-11 the reads go through pipeline_client._psql, so they
inherit the multiplexed wrapper, the bounded transport retry with
backoff, and stage-labeled transport errors (previously this script
made one bare attempt and exited 1 on any transport hiccup).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline_client as pc


def run_sql(sql):
    try:
        out = pc._psql(sql)
    except pc.TransportError as e:
        print(f"query failed: TRANSPORT_ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    return out.splitlines()


def main():
    args = sys.argv[1:]
    if "--mark" in args:
        ids = args[args.index("--mark") + 1]
        idlist = ",".join(str(int(x)) for x in ids.split(","))
        run_sql(f"UPDATE calc_jobs SET reported_at=now() WHERE id IN ({idlist})")
        print(f"marked reported: {idlist}")
        return
    if "--status" in args:
        rows = run_sql("SELECT status, count(*) FROM calc_jobs GROUP BY status ORDER BY 1")
        for r in rows:
            print(r)
        return
    where = "reported_at IS NULL AND" if "--all" not in args else ""
    rows = run_sql(
        "SELECT id, kind, status, requested_by, "
        "COALESCE(exit_info->>'seconds','?'), "
        "replace(LEFT(COALESCE(result,''), 2000), chr(10), ' / ') "
        f"FROM calc_jobs WHERE {where} status IN ('done','failed') "
        "ORDER BY id DESC LIMIT 300")  # was 20 until 2026-11-04: lane traffic
        # outran the cap and a 1,022-job reporting backlog accumulated
    if not rows:
        print("NO_UNREPORTED_RESULTS" if "--all" not in args else "NO_FINISHED_JOBS")
        return
    for r in reversed(rows):
        parts = r.split("|", 5)
        print(f"--- job {parts[0]} [{parts[1]}] {parts[2]} by {parts[3]} ({parts[4]}s)")
        print(parts[5] if len(parts) > 5 else "")


if __name__ == "__main__":
    main()
