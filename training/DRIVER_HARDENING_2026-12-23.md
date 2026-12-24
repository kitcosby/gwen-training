# Driver hardening — counts derived from the logs (2026-12-23)

Kit approved 2026-12-23 ("Harden the drivers — derive counts from the
logs") after flagging that counts and rotation pointers keep getting
lost or reset: mutable state files rewritten from stale copies or
fresh defaults silently rewind them. The append-only logs never
reset, so they are now the authority. Each driver's state file is
demoted to a cache: at startup the driver re-derives its counters
from its log, corrects the cache where they disagree (the log wins),
prints a `RECONCILE ...` line per correction, and — manual/study —
appends a `RECONCILE` note line to the log naming what was corrected.
A disagreement is never silently discarded. Every state write in all
three drivers is now write-then-readback-verified (tmp file, compare,
atomic replace, read back, compare; RuntimeError on mismatch).

Each driver also gained `--reconcile-check`: prints derived vs
stored for every reconciled field and exits without running a
session and without modifying anything.

Backups (pre-harden originals, alongside the drivers in
~/workspace/gwen/pipeline/):
- verify_driver.py.bak-20261223-pre-harden
- manual_driver.py.bak-20261223-pre-harden
- study_driver.py.bak-20261223-pre-harden

Installed 2026-12-23 ~09:06 PT with no driver process running and
no lock held (checked by pgrep and the lock files immediately
before the copy). No live session was run as a test.

## verify_driver.py — log: verification_ledger.md

Derived at startup (from the last GRADED ledger entry; INCOMPLETE
does not advance the rotation or pass the turn):
- `next` — bank index following the last graded entry's task
  (bank order v01..v09, wrapping).
- `student` — the other roster student from the last graded entry's
  student. Pre-2026-12-14 ledger lines carry no student field; those
  cycles were Gwen's by construction.

Left stored:
- `history` — a mirror of the ledger (371 entries for 371 cycle
  lines); no decision reads it.

Reconcile notes for verify are printed in the run output only — the
ledger stays pure cycle lines.

Reconcile-check (installed copy, 2026-12-23 09:06 PT):
```
RECONCILE-CHECK verify_driver (log = verification_ledger.md)
  next: stored=6 derived=6 OK
  student: stored='dee' derived='dee' OK
  ledger: cycles=371 graded=214 graded this rotation=6 VERIFIED this rotation=0
  history: stored (mirror of the ledger; no decision reads it)
```
Matches the known-good values: next index 6 (v07), student dee,
rotation in progress with 6 graded (v01 PM Dee, v02 PM Gwen,
v03 PM Dee, v04 PM Gwen, v05 PM Dee, v06 PM Gwen), 0 VERIFIED.
(Two ledger entries carry multi-line error text inside their
detail; the parser skips non-cycle lines and still lands on 371
cycle entries, matching the state history length.)

## manual_driver.py — log: manual_log.md

Derived at startup from the session lines (pre-2026-12-14 lines
carry no student= field — Gwen was the only student):
- `clean_counts[student][task]` — count of that student's
  outcome=CLEAN sessions for the task.
- `retired[student]` — tasks with clean count >= 3 (Kit's
  three-clean rule). Compared as sets; when written, the stored
  order is preserved for tasks already listed and newly retired
  tasks append in the order they reached 3 in the log.
- `next_student` — the other student from the last non-INCOMPLETE
  session (alternation advances on non-INCOMPLETE sessions).
- `dee_lookup_streak` — Dee's consecutive most-recent sessions
  (tail of log) with lookup=ok unassisted, stopping at the first
  assisted / failed / INCOMPLETE one.
- `next_index` — derived in a second stage once the live task list
  is fetched: (index of the last non-INCOMPLETE session's task in
  the current manual.tasks enumeration, protocol excluded, ORDER BY
  task_id) + 1, modulo the list length — exactly the semantics the
  driver has always written. If the last task is no longer in the
  enumeration, the stored value is kept.

Left stored:
- `ladder_memory` — working state with no complete log
  representation (per-step failure classes/rungs); writes are
  read-back verified instead.
- `history` — capped mirror (50), not a counter.

Reconcile-check (installed copy, 2026-12-23 09:06 PT; next_index
derived against the live DB enumeration, 31 tasks):
```
RECONCILE-CHECK manual_driver (log = manual_log.md)
  next_student: stored='dee' derived='dee' OK
  dee_lookup_streak: stored=5 derived=5 OK
  clean_counts: stored=... derived=... OK   (identical dicts; gwen: check-lab-bible-counts 4, check-disk-usage-logs 3, check-lab-rtheory-counts 3, check-pipeline-runner 3, check-postgres-activity 3, check-recent-failures 3, check-disk-usage 1, check-memory-usage 1, check-ollama-models 1, report-drill-1 1, report-drill-2 1; dee: {})
  retired: stored=... derived=... OK (as sets)   (gwen: the same six tasks; dee: [])
  next_index: stored=4 derived=4 OK
  ladder_memory: stored (working state; no complete log representation; writes are read-back verified)
  history: stored (mirror; capped at 50)
```

### dee_lookup_streak — derivation result

Stored said 5; the suspicion was that the log might support only 3
(the scaffold fade fired at 3). The log supports **5**. Dee's five
most recent sessions all show lookup=ok unassisted, and the log's
own per-session streak fields climb 1,2,3,4,5 across them:
- 2026-12-22 08:26 use-lampy-connector-read-1 — lookup=ok (streak 1)
- 2026-12-22 16:20 use-lampy-connector-read-3 — lookup=ok (streak 2)
- 2026-12-22 22:26 use-lampy-connector-write-2 — lookup=ok (streak 3; fade fired here)
- 2026-12-23 02:26 check-disk-usage — lookup=ok (streak 4)
- 2026-12-23 06:27 check-httpd — lookup=ok (streak 5)

The run stops at 2026-12-22 02:21 report-drill-2 (lookup=assisted).
The fade fired when the streak *reached* 3; the counter kept
counting later unassisted lookups. Derived = stored = 5; no
correction needed, and the scaffold stays off either way (the
driver tests streak < 3).

## study_driver.py — log: study_log.md

Derived at startup:
- `drafter` — the other student from the last completed session's
  drafter (roles swap after sessions that reached the draft phase;
  STUDENTS_UNREACHABLE sessions write no log line and swap nothing,
  so the log and the state semantics agree).
- `problem_pointer` — count of completed sessions (log lines with
  program != not-run): exactly the sessions that advanced it.
- `drill_index` — count of drill problems recorded in the log.

Left stored:
- `redo_index` — NOT derivable faithfully: it is a position inside
  the current redo-candidate list, which is rebuilt from
  manual_state's history at selection time; the study log does not
  record the candidate list. Kept stored (writes verified).
- `history` — capped mirror (50).

Known derivation caveat (drill_index): the pointer counts
drill_problem() calls, and one call pattern leaves no trace in the
log — an unsound-key drill regenerated once whose replacement was
sound consumes two indices for one logged drill session. The log
shows zero not-run/INCOMPLETE lines and the derived count equals
the stored 48 exactly, so no such event has occurred; if one ever
does, the log-derived value will lag the call count by the number
of invisible regenerations, and startup reconcile will correct the
cache down to the log (the log wins by design).

Reconcile-check (installed copy, 2026-12-23 09:06 PT):
```
RECONCILE-CHECK study_driver (log = study_log.md)
  drafter: stored='dee' derived='dee' OK
  problem_pointer: stored=97 derived=97 OK
  drill_index: stored=48 derived=48 OK
  log sessions: completed=97 drills=48 redos=49
  redo_index: stored=3 (not derivable — a position in the current redo-candidate list; kept stored)
  history: stored (mirror; capped at 50)
```
(The study census file, ~/workspace/gwen/finetune/study_census.jsonl,
has 20 lines = the 20 outcome=CLEAN sessions in the log — consistent;
it was already append-only and is unchanged.)

## Verification performed

- python3 -m py_compile clean on all three drivers (scratch and
  installed copies).
- --reconcile-check run on the installed copies: every derived
  field matches the stored value and the 2026-12-23 ~08:50 PT
  known-good values. Check mode modified nothing (state-file mtimes
  and log line counts unchanged: ledger 373 lines, manual_log 160,
  study_log 97).
- Correction path tested without a live session (17 checks, all
  pass): deliberately corrupted state dicts fed to each driver's
  reconcile function are corrected to the log-derived values
  (verify next 0->6, student gwen->dee; manual next_student,
  streak 0->5, clean_counts rebuilt, retired rebuilt, next_index
  0->4 against the live task list; study drafter/pointers
  0->dee/97/48, redo_index untouched), reconcile is silent when the
  cache agrees, ladder_memory is untouched, and save_state
  round-trips byte-identical JSON.
- Diffs vs the backups are additive except the replaced direct
  state-write lines (now save_state calls) and one import line
  (verify gained `os`).

Untouched, as specified: verify_bank.json, the manual seed SQL,
students.json, all crons, prompts, grading, rotation order,
alternation rules, output formats, census writes.
