import subprocess

BIN = "/usr/local/pgsql/bin/"

def run(cmd, timeout=300, inp=None):
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, input=inp)
    return out.returncode, (out.stdout or "")[-400:], (out.stderr or "")[-400:]

rc, so, se = run([BIN + "createdb", "-U", "postgres", "gwen_lab_rtheory"])
print("createdb:", rc, se.strip()[:200])

dump = subprocess.run([BIN + "pg_dump", "-U", "postgres", "--no-owner", "rtheory"],
                      capture_output=True, text=True, timeout=600)
print("pg_dump rc:", dump.returncode, "bytes:", len(dump.stdout or ""), (dump.stderr or "")[-200:])
if dump.returncode == 0:
    rc, so, se = run([BIN + "psql", "-U", "postgres", "-d", "gwen_lab_rtheory",
                      "-v", "ON_ERROR_STOP=0", "-q"], inp=dump.stdout, timeout=600)
    print("restore rc:", rc, se.strip()[:300])
    rc, so, se = run([BIN + "psql", "-U", "postgres", "-d", "gwen_lab_rtheory", "-At", "-c",
                      "select 'theorems='||count(*) from theorems;"])
    print("verify:", so.strip(), se.strip()[:200])
print("== clone done ==")
