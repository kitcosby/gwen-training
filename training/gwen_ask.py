import json
import os
import sys
import urllib.request

prompt = open(sys.argv[1], encoding="utf-8").read()
# Model: argv[2] wins, then $GWEN_MODEL, then the historical default so
# every pre-2026-12-14 caller behaves exactly as before. (Two-student
# class, Kit 2026-12-14: verify_driver passes the active student's
# model explicitly; see pipeline/students.json.)
model = (sys.argv[2] if len(sys.argv) > 2 else None) \
    or os.environ.get("GWEN_MODEL") or "gwen:latest"
payload = json.dumps(
    {"model": model, "prompt": prompt, "stream": False}
).encode("utf-8")
req = urllib.request.Request(
    "http://localhost:11434/api/generate",
    data=payload,
    headers={"Content-Type": "application/json"},
)
with urllib.request.urlopen(req, timeout=900) as resp:
    out = json.loads(resp.read().decode("utf-8"))
print(out.get("response", ""))
sys.stdout.write(
    "\n---META--- "
    + json.dumps(
        {k: out.get(k) for k in ("done", "total_duration", "eval_count", "prompt_eval_count")}
    )
    + "\n"
)
