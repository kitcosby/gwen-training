#!/usr/bin/env python3
"""stage_calc.py — stage a calculation into Gwen's pipeline queue.

Usage:
    stage_calc.py --kind wolfram [--by Muse] [--timeout 300] job.wl
    stage_calc.py --kind python  [--by gwen] program.py
    stage_calc.py --kind sql [--db gwen_lab_rtheory] [--writable] q.sql
    stage_calc.py --kind wolfram -          # payload from stdin

Inserts one row into gwen_training.calc_jobs on the Lampy PostgreSQL
and prints the new job id. Since 2026-11-11 this is a thin CLI over
pipeline_client.stage(), so staging inherits the multiplexed
transport, the bounded retry with backoff, and idempotent
stage_tokens (previously this script made one bare attempt through
the plain wrapper and echoed the SQL through a shell string).
"""
import argparse, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline_client as pc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", required=True, choices=["wolfram", "python", "sql", "sage"])
    ap.add_argument("--by", default="Muse")
    ap.add_argument("--db", default=None)
    ap.add_argument("--writable", action="store_true")
    ap.add_argument("--timeout", type=int, default=None)
    ap.add_argument("file")
    a = ap.parse_args()
    payload = sys.stdin.read() if a.file == "-" else Path(a.file).read_text()
    try:
        jid = pc.stage(a.kind, payload, by=a.by, db=a.db,
                       writable=a.writable, timeout=a.timeout)
    except pc.TransportError as e:
        print(f"staging failed: TRANSPORT_ERROR: {e}", file=sys.stderr)
        return 1
    print(jid)
    return 0


if __name__ == "__main__":
    sys.exit(main())
