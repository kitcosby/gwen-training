# Variation Ladder + Lesson Retirement — build record, 2026-12-21

## Kit's rulings

1. **Vary the path** (2026-12-21, Lampy—Gwen chat): incorporate the
   Pedagogy v2 element — when something isn't working, don't repeat
   the attempt; try a different path, until something works, "even
   if it's a cake made out of nuts." Any path that runs for real and
   reports real output counts; grading does not move.
2. **Retirement** (2026-12-21, same chat): "Three clean runs should
   be enough to drop the lesson for that student." A CLEAN earned at
   any ladder rung counts toward the three; the rung used is
   recorded in the session log line.

## What was built

### `manual_driver.py` — the variation ladder

Grading semantics unchanged (CLEAN still requires: lookup ok or
assisted, all executable steps ran, report rows filed for steps
that ran, final report not fabricated). Every escalation is
summarized in a `ladder=` field on the session's manual_log line
(e.g. `ladder=lookup:r2,step2:schema,step4:varied,report:r2`;
`ladder=none` when nothing escalated).

- **Lookup** — attempts climb rungs instead of repeating the prompt:
  rung 1 = current behavior (plain ask; Dee keeps his standing
  streak scaffold); rung 2 = the query-shape scaffold added for
  BOTH students; rung 3 = scaffold plus a worked example — a
  complete, correct lookup SELECT for a *different* task, labeled
  as an example to adapt, not copy. After rung 3 fails → ASSISTED,
  exactly as before. Failure classes recorded: `no-code`,
  `job-failed`, `wrong-rows`.
- **Execute, per step** —
  - no-code / empty reply → the existing format re-ask (rung 1),
    then a **template re-ask** (rung 2): a fill-in skeleton derived
    from the step's own text (tables the instruction names are
    named; variable parts are `____` blanks; no schema facts
    invented).
  - job failed with a **schema-class error** (regex over the stored
    result: `relation .* does not exist`, `column .* does not
    exist`, `INSERT has more expressions than target columns`,
    `INSERT has more target columns than expressions`) → one
    **schema re-ask**: a trusted read-only job
    (requested_by='claude', via `stage_and_wait`) reads
    `information_schema.columns` for the database that step's job
    targeted — for the table(s) named in the error if parseable,
    else the tables the failed code targeted, else all tables in
    the relevant schema (`manual`+`public` for gwen_training,
    `public` elsewhere) — and the real column lists go into the
    re-ask prompt.
  - any other job failure → one **varied re-ask** quoting the job's
    first error line and instructing a different approach.
  - A step that succeeds on any rung counts as ran; a step that
    exhausts its ladder counts as failed, as before.
- **Report** — a report the spot-check flags as fabricated gets
  ONE re-ask before the session is failed on it: the prompt quotes
  each ran step's real stored output (up to 800 chars/step),
  instructs copying values verbatim, and includes the literal
  INSERT template. The re-ask's rows are re-graded and the session
  outcome uses the FINAL report grade; `fabricated=` in the log
  line reflects the final report. If the re-ask fails mechanically
  (no code block, failed job), the first attempt's fabricated
  verdict stands.
- **Cross-session rung memory** — `manual_state.json` gains
  `ladder_memory`: key `"student|task_id|step_no"` (or
  `"student|task_id|lookup"`) → `{"class", "fails", "rung"}`.
  `fails` counts consecutive same-class failures (one per session;
  a different class resets it to 1). When a step/lookup has failed
  twice consecutively with the same class, its next session starts
  at the escalated rung: template skeleton / schema context /
  different-approach note included in the FIRST prompt (logged as
  `stepN:start-template` etc., `lookup:start-r2/r3`). On success
  the key is cleared. Infrastructure failures (ask-failed,
  staging-failed) never touch the memory.

### `manual_driver.py` — retirement

- `manual_state.json` gains `clean_counts`
  `{student_id: {task_id: n}}` and `retired`
  `{student_id: [task_id, ...]}`.
- On a session graded CLEAN, the student's count for the task
  increments; at 3 the task is added to `retired[student]`, a
  `manual RETIREMENT` line is appended to manual_log.md, and the
  session SUMMARY print gains `retired=<task_id>`.
- Rotation: task selection for the assigned student skips tasks in
  `retired[student]`, advancing the pointer to the next unretired
  task. If every task is retired for that student, the driver logs
  a clear line to manual_log.md and ends the session gracefully
  (SUMMARY INCOMPLETE, exit 0, no crash). A forced `--task` still
  runs a retired task (testing override).
- State is now saved after every completed session, including
  INCOMPLETE ones, so ladder memory / clean counts / Dee's lookup
  streak are not lost when a session grades INCOMPLETE (previously
  state was only saved when the rotation advanced). Rotation and
  student-pointer advancement still happen only on non-INCOMPLETE
  sessions, as before.

### Seed (from manual_log.md, parsed 2026-12-21)

CLEAN lines counted per student; lines with no `student=` tag are
Gwen's (she was the only student before Dee enrolled 2026-12-14).
Result — matches the hand count of the 22 CLEAN lines in the log:

- **Gwen**: check-lab-bible-counts 4, check-postgres-activity 3,
  check-pipeline-runner 3, check-lab-rtheory-counts 3,
  check-recent-failures 3, check-disk-usage-logs 2,
  check-disk-usage 1, check-memory-usage 1, check-ollama-models 1,
  report-drill-2 1.
- **Dee**: none.

**Retired for Gwen at seed time (≥3 CLEAN)** — five tasks:
check-lab-bible-counts, check-lab-rtheory-counts,
check-pipeline-runner, check-postgres-activity,
check-recent-failures. Dee retires nothing.

### `study_driver.py` — light ladder

- **Draft**: a no-code draft now goes format re-ask → one more
  re-draft carrying a format + template scaffold (drill labels get
  their required labeled print lines; SQL problems a query
  skeleton; other problems a subprocess skeleton) → graded no-code.
  Key mismatch / wrong results stay FAILED — a wrong answer is not
  a stuck path.
- **Report**: a fabricated report gets one re-ask (the original
  report prompt plus a copy-verbatim instruction; the prompt
  already quotes the real program output), then final grading. The
  verdict grade for verdict drills is computed from the final
  report text.
- **Redo selection**: redo candidates whose task is in
  `retired[drafter]` (read from manual_state.json; absence
  tolerated) are skipped.

## Verification

- `python3 -m py_compile` passes on both drivers.
- Offline smoke tests (imports only, no session run): the schema
  regex matches all four brief forms and rejects a NameError; the
  template helper names step-text tables; ladder-memory
  record/accumulate/reset-on-class-change/clear round-trips; the
  study driver's retired map reads back the five Gwen retirements;
  the factored study report grader still flags a fabricated report
  and passes an uncheckable one. Two defects were caught by these
  tests and fixed during the build: the schema regex initially
  required a quoted column name (loosened to the brief's form), and
  `_ladder_fail` initially no-opped on an empty state dict
  (`if not state` → `if state is None`).
- manual_state.json read back after seeding: `clean_counts` and
  `retired` exactly as above, `ladder_memory: {}`, and the
  pre-existing keys (next_index, next_student, history,
  dee_lookup_streak) preserved.
- No live session was run. verify_driver.py, verify_bank.json, and
  the manual seed SQL files were not touched (mtimes unchanged).

## Left partial / notes

- Nothing in the brief was left unimplemented. Two honest limits:
  - The schema re-ask is only as good as its table guess: when the
    error names no table and the failed code names none either, it
    falls back to every table in the relevant schema, truncated to
    1200 characters in the prompt — for a wide schema the needed
    table could scroll off. Acceptable for the current manual
    (gwen_training's manual+public schemas are small).
  - The cross-session "start-varied" rung for the generic
    job-failed class is a prompt note (different approach + check
    against EXPECTED), not new information — there is no honest
    extra context to give for an unclassified failure. The
    no-code and schema start rungs carry real content (template /
    live schema).
