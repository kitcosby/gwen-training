# Training switch — Gwen's training moves to the manual database

**When:** 2026-12-08, on Kit's direct order in the Lampy — Gwen chat
("Let's switch Gwen's training over to the new database and expand a
training material").

## What changed

1. **The manual grew (Phase A).** 12 tasks added to schema `manual`
   in `gwen_training` (seed: the v2 section of `schema.sql`, also kept
   as `seed_v2.sql`): check-httpd, check-postgres-activity,
   check-lab-rtheory-counts, check-lab-bible-counts,
   check-memory-usage, check-supervisor-program-list,
   check-pipeline-runner, check-ollama-models, check-james-ports,
   check-disk-usage-logs, check-recent-restarts, and the worked
   reporting task report-service-status-summary. Every procedure was
   run live before seeding. A check-gateway-health task was dropped —
   no clean read-only local health endpoint for the MCP gateway could
   be verified. Live counts after the seed: **23 tasks, 86 steps**
   (the count includes `use-lampy-connector-read` /
   `use-lampy-connector-write`, added earlier the same day by GPT's
   lane; they are in the live DB but not in `schema.sql`).

2. **New driver (Phase B).** `~/workspace/gwen/pipeline/manual_driver.py`
   runs one manual task per session in rotation
   (`~/workspace/gwen/training/manual_state.json`; `protocol` is the
   standing instruction, never an assignment):
   - **Lookup** — Gwen writes the SQL fetching the task's steps from
     `manual.steps`; graded on row count + step_no set against the
     real rows. One corrective re-ask; two failures → the driver
     supplies the steps and the session is ASSISTED.
   - **Execute** — per step, she writes one python program (subprocess
     for shell commands) or the step's own SQL; staged as
     requested_by='gwen'; graded ran / failed / empty. Steps that only
     say "report the previous steps" are handled by the Report phase.
   - **Report** — she writes INSERTs into `manual.reports` (writable
     SQL job), one row per step actually ran, observations quoting
     real output or NOT OBSERVED. Rows are read back from the table
     and spot-checked: a number or status word an observation claims
     must appear in that step's stored job output, else the row is
     FABRICATED and the session's report grade fails.
   - Session outcomes: CLEAN / ASSISTED / FAILED / INCOMPLETE.
     Sessions append to `manual_log.md` and `tutor/log.md` and print
     SUMMARY lines. Lock: `manual_driver.lock`, same 35-minute /
     dead-pid discipline as the loop driver.
   - Smoke test (2026-12-08 10:33 PST, task check-disk-usage): lookup
     OK on Gwen's own query (job 54039, 3 rows, steps [1,2,3]);
     execute step 1 FAILED (her program job failed), step 2 EMPTY
     (job done, no output); report phase skipped (no steps ran), 0
     rows, fabricated=no; outcome FAILED. The driver mechanics —
     staging, grading, logging — all worked; the failures were Gwen's
     programs, her known weak leg.

3. **The cron switched (Phase C).** Job `gwen-tutor` (goal-owned,
   interval 2h, America/Los_Angeles — schedule verified unchanged by
   read-back) now runs
   `python3 ~/workspace/gwen/pipeline/manual_driver.py --budget 1200`
   with the same speech rules (the crash bullet now points at
   `manual_log.md` / steps instead of `loop_log.md` / loops). Title:
   "Gwen tutor — manual-database training sessions".

## What did NOT change

- `loop_driver.py`, `skills_matrix.json`, and the Pedagogy v2 record
  stay on disk untouched. No more loop sessions are scheduled.
- The verify cycle (`gwen-verify-cycle`) is a separate job and is
  unchanged.
- The manual remains inspect-and-report only; no checklist restarts,
  deletes, or mutates anything.

## How to switch back

Edit job `gwen-tutor` (cron.update, same schedule) restoring the
Pedagogy v2 body — its text is in this chat's history and in the
cron's file history — with the run command
`python3 ~/workspace/gwen/pipeline/loop_driver.py --loops 4 --budget 1200`.
`manual_driver.py`, `manual_state.json`, and `manual_log.md` can stay
in place; nothing in the loop driver reads them.
