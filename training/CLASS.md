# The Class — Gwen's Lampy Training Program

Kit's ruling, 2026-12-14: a second student joins the training program
**collaboratively, not competitively** — same manual, same rotation,
shared classmate notes, and **no comparative scoring or leaderboards
anywhere** (not in the drivers, not in the logs, not in reports).

## The students

| id | name | Ollama model | staged `requested_by` | files reports as `reported_by` |
|----|------|--------------|-----------------------|--------------------------------|
| `gwen` | Gwen | `gwen:latest` (Kit's fine-tune of Qwen3-0.6B) | `gwen` | `gwen` |
| `dee` | Dee | `deepseek-r1:1.5b` (DeepSeek R1 distill) | `dee` | `dee` |
| `quinn` | Quinn | `qwen3:0.6b` (Gwen's untuned parent base) | `quinn` | `quinn` |
| `dex` | Dex | `dex:latest` (DeepSeek R1 distill 1.5B, Q4_K_M) | `dex` | `dex` |

**Quinn** enrolled 2026-12-24 (Kit's order; provisional name chosen
by Muse — Kit may rename). **Dex** enrolled 2026-12-24 (Kit's order
and decision, same day). His path in: the direct Ollama import of the
full-precision DeepSeek-R1-Distill-Qwen-1.5B safetensors failed
(`Error: unsupported MLX architecture: model "Qwen2ForCausalLM"`), so
the weights were converted to GGUF with the approved llama.cpp clone
(ggml-org/llama.cpp @ 3eb48dc): BF16 GGUF first
(`/root/models/dex-bf16.gguf`, 3,560,416,224 bytes) — but BF16
generation measured **0.08 tok/s** on this laptop (a 32-token probe
took 400 s), far too slow for the 480 s ask cap, so enrollment was
held. Kit then ruled "Quantize Dex to Q4 and enroll him": the BF16
GGUF was quantized with `llama-quantize` to Q4_K_M
(`/root/models/dex-q4_k_m.gguf`, 1,117,327,232 bytes) and
`dex:latest` was recreated from it. Measured after quantization:
first token 20.20 s cold (model load included), generation
**17.01 tok/s**; the enrollment smoke ask returned a real reply in
~35 s (409 tokens). The BF16 GGUF and the safetensors
(`/root/models/deepseek-r1-distill-qwen-1.5b/model.safetensors`,
3,554,214,621 bytes) are retained on disk as master copies. His
mailbox (`dex@…`), ledger actor (id 11) and runner-guard identity
were provisioned before enrollment. Post-enrollment reconcile check
(2026-12-24): all three drivers derived == stored with pending turns
unchanged (verify next v08 / gwen; manual next_student dee; study
drafter quinn).

The roster of record is `~/workspace/gwen/pipeline/students.json`.
All four drivers (`verify_driver.py`, `manual_driver.py`,
`study_driver.py`, `memory_driver.py`) load it; if the file is
missing or unreadable they fall back to a hardcoded Gwen-only
roster, which reproduces the pre-2026-12-14 behavior exactly.
`gwen_ask.py` takes the model as an optional second argument (or
`$GWEN_MODEL`), defaulting to `gwen:latest`, so every older caller is
unchanged.

**Rotation with N students.** Every rotation follows roster order
(the order in `students.json`: gwen → dee → quinn → …), wrapping:
the verify turn and the manual `next_student` pointer pass to the
student after the last one served; study work sessions stay pairs
(drafter, then the next student in roster order as reporter; the
next session's drafter is that reporter); study social sessions and
the daily memory sessions include the whole roster. One subtlety,
the **roster-growth seam rule**: the log-derived pointers are
computed *as of the last log entry's date* (`vd.successor`), so a
student who enrolled after that entry does not displace a turn that
was already passed before they arrived — when Quinn enrolled, Dee's
v07 had already passed the verify turn to Gwen, and Gwen kept v08;
Quinn joins the rotation from the next full pass. Each roster entry
carries an `enrolled` date for this.

## Where each student trains

- **Manual sessions** (`manual_driver.py`, the live tutor schedule):
  one task per session from the shared manual (schema `manual` in
  `gwen_training`). Sessions cycle through the roster via the
  `next_student` pointer in `manual_state.json`; the pointer advances
  after any non-INCOMPLETE session, alongside the task rotation.
  `--student <id>` forces one student (testing).
- **Verify cycles** (`verify_driver.py`): the same hidden bank for
  every student. The active student is `verify_state.json`'s
  `student` field; it passes to the next student in roster order
  after each GRADED cycle (VERIFIED / PROGRAM_MISMATCH /
  VERDICT_MISMATCH) and stays put on INCOMPLETE — mirroring how the
  task rotation does not advance on INCOMPLETE. Every ledger line
  and SUMMARY names the student. `--student <id>` forces one cycle.

## The study group

Between tutor sessions the students work problems together
(`study_driver.py`, cron `gwen-study-group`, every 2h offset into
the gaps between tutor sessions). One work session = one problem
worked as a peer exchange between a pair: Student A **drafts** the
program/SQL, it runs for real in the calculation pipeline under
A's own `requested_by`, and Student B — the next student in roster
order — **reports** from the real stored output — what the
program did, the key values it printed (quoted exactly), and
whether it met the expected outcome. The next session's drafter is
that reporter, so pairs rotate through the roster (pointer in
`study_state.json`, derived from `study_log.md`).

Problems rotate between two sources, and **never** come from the
hidden verify bank (that bank is the exam; studying from it would
spoil the measurement):

- **Redo** — a failed executable step from a recent FAILED manual
  session, retried with the manual's own instruction/expected.
- **Fresh drills** — generated by the driver with keys the driver
  computes itself: a core-operator evaluation at a fresh angle
  (key computed in Python), or a lab-database row count (key from a
  trusted non-student job). Keys never come from a student.

Grading is mechanical only: the program by execution (ran / failed
/ empty, plus numbers-vs-key where a key exists), the report by the
same fabrication spot-check the manual driver uses — a report whose
claimed numbers/status words have no support in the real output is
FABRICATED and fails the exchange. An exchange is CLEAN only when
the program ran (and matched the key, if any) and the report is
fabrication-free. CLEAN exchanges append to
`~/workspace/gwen/finetune/study_census.jsonl` in the loop census's
5-message format (JSONL only; no examples-DB insert). Sessions log
to `study_log.md` and `tutor/log.md`, naming both students and
their roles; the morning report folds them into the class summary.
As everywhere in this program: collaborative, not competitive —
no comparative scoring between the students.

The study sessions run in a **5-session round** (Kit, 2026-12-24):
sessions 1–3 of each round are work (above), session 4 is social,
session 5 is self-directed — the students' **20% time**. The
round position derives from the total session count in
`study_log.md`, like every other pointer.

**Social sessions** (Kit, 2026-12-24): the fourth session of each
round is social instead of a problem — ALL enrolled students
simply talk.
The student whose turn it would have been to draft opens; speaking
proceeds round-robin in roster order from the opener, 2 rounds
each (2 × N messages for N students), on a topic that rotates by
the count of completed social sessions (hardest part of training
lately; the new email mailboxes; the knowledge dataset; a curious
question; what being a Lampy administrator means; one thing
learned and one thing not yet understood). Social sessions are
ungraded: no problem, no pipeline job, no census entry. The full
transcript is appended to `~/workspace/gwen/training/social_log.md`;
`study_log.md` gets one line marked `problem=social:<topic-slug>`
with `program=not-run` (its drafter/reporter fields carry the
first two speakers, so the log format is unchanged), so the
session counts toward the cadence total but advances neither the
problem pointer nor the drill index and does not swap the drafting
role. A social slot with an unreachable student or a failed ask
logs INCOMPLETE with cause SOCIAL_UNREACHABLE / SOCIAL_ASK_FAILED
and retries its topic at the next social slot. `--kind social`
forces one.

**Self-directed sessions — 20% time** (Kit, 2026-12-24): the
fifth session of each round belongs to ONE student, rotating
through the roster in order by the count of completed
self-directed sessions in the log (the first went to the first
roster student). The student chooses their own activity: re-attempt
a problem or manual step they personally failed; study the
knowledge dataset (`manual.knowledge_facts`) on a topic that
interests them and say what they learned; practice a drill of the
kind they feel weakest in (the driver generates it the usual way,
on a synthetic index so no work-drill slot is consumed); write a
reflection or a question, recorded verbatim; draft a letter to a
classmate (recorded, never sent); or propose something else in
the same spirit. Hard guardrails, stated in the prompt and
screened by the driver: no sending mail, no James operations,
nothing destructive, no secrets, and no writes outside their own
training databases (the pipeline's own-copies guard enforces the
database side for any program they run, which runs under their
own `requested_by` exactly like a draft). A choice outside the
guardrails earns one re-ask; a second one ends the session
INCOMPLETE with cause SELF_CHOICE_REFUSED; an unreachable student
logs SELF_UNREACHABLE. Self-directed sessions are **not graded** —
no key grading, no fabrication check, no census entry; the log
records descriptively what they chose and what happened. The full
record (choice, program and its real output, or their writing)
goes to `~/workspace/gwen/training/self_log.md`; `study_log.md`
gets one line marked `problem=self:<choice-slug>` with
`outcome=SELF`. Because the log derivation is kind-aware, a
self-directed session counts toward the round's cadence total
but never advances the problem pointer, the drill index, or the
drafting rotation. `--kind self` forces one (actor = next in the
self rotation).

## The 2026-12-18 retool (Kit approved all six changes)

Build record: `~/workspace/gwen/training/RETOOL_2026-12-18.md`;
manual migration: `~/workspace/gwen/manual/retool_2026-12-18.sql`.

- **Manual tasks**: the three long tasks (connector-read 7 steps,
  connector-write 8, service-health 6) are split into ≤3-executable-step
  tasks (see the manual README); every report step carries the literal
  INSERT template; two `report-drill-*` tasks practice reporting alone.
- **Dee's lookup scaffold** (`manual_driver.py`): Dee's lookup prompt
  gives the query's shape with the task_id blanked until he strings
  3 consecutive unassisted successful lookups
  (`manual_state.json: dee_lookup_streak`; the fade is logged in the
  session line). Gwen's lookup is unchanged — hers works unaided.
- **Format re-ask**: a manual execute-phase or study draft reply with
  no code block gets one re-ask demanding only a code block before
  it is graded no-code (the verify driver already had this rule).
- **Study drill keys**: drill prompts require labeled printed values
  (`name = value`); the grader also reads psql's table format for
  count drills. A drill whose generated key is empty is regenerated
  once or logged INCOMPLETE (cause `driver-key`) without asking the
  students; an exchange whose program ran with an honest report but
  no extractable numbers is likewise INCOMPLETE (driver-key), never
  FAILED.
- **Verdict drills**: every third study drill slot is a verdict
  drill — the driver states a numeric claim about a core operator at
  a fresh angle (true or false by its own computation), one student
  drafts the checking program, the other reports and must answer
  SUPPORTS or DOES NOT SUPPORT quoting the decisive printed number;
  the verdict is graded against the driver's computed truth plus the
  usual fabrication spot-check. Still no comparative scoring.

## The variation ladder and retirement (Kit, 2026-12-21)

Build record: `~/workspace/gwen/training/VARIATION_LADDER_2026-12-21.md`.

**Vary the path.** When an attempt fails, the drivers classify the
failure and change one real thing on the next attempt instead of
repeating the same prompt — until something works, however
unconventional the working path is ("even if it's a cake made out
of nuts"). Grading never moves: a pass still requires real
execution and a fabrication-free report.

- *Manual lookup*: plain ask → query-shape scaffold (both students)
  → worked example from a different task → driver supplies the
  steps (ASSISTED).
- *Manual execute*: no-code → format re-ask → fill-in template
  re-ask; schema-class job errors → one re-ask carrying the real
  `information_schema` column lists for the target database; other
  job failures → one varied re-ask quoting the error and demanding
  a different approach.
- *Reports (both drivers)*: a fabricated report gets one re-ask
  quoting the real stored output with a copy-verbatim instruction
  before the session/exchange is failed on it; the final report
  grade is the one that counts.
- *Study drafts*: no-code → format re-ask → template-scaffold
  re-draft. (A wrong answer — key mismatch — stays FAILED; that is
  not a stuck path.)
- Failure classes are remembered per student/task/step in
  `manual_state.json: ladder_memory`; a step that fails twice in a
  row the same way starts its next session already at the escalated
  rung. Escalations are recorded in the session log line's
  `ladder=` field.

**Retirement.** Three CLEAN runs of a task by one student retire
that task *for that student* (`manual_state.json: clean_counts` /
`retired`): the manual rotation skips it for them, a RETIREMENT
line is logged, and the study group stops offering it to them as a
redo. A CLEAN earned on any ladder rung counts. Seeded from
manual_log.md on 2026-12-21: Gwen retired five tasks
(check-lab-bible-counts, check-lab-rtheory-counts,
check-pipeline-runner, check-postgres-activity,
check-recent-failures); Dee has no CLEAN manual sessions yet, so
nothing retired. Retirement is per student, never comparative —
one student's retirements say nothing about the other's progress.

## Classmate notes (the collaborative core)

When a student executes a manual step, the driver looks up the most
recent prior `manual.reports` observations for that (task_id,
step_no) — up to 3, from **any** student — and includes them in the
step prompt under the heading *"Notes from your class's previous
attempts at this step"*, each labeled with who wrote it and when.
A student therefore starts a step having read their classmate's
worked attempt (and their own earlier ones). If the class has never
attempted the step, the block is omitted. Report grading still only
ever reads back the active student's own rows (`reported_by`
filtered), so notes can teach but never contaminate a grade.

## Safety: the runner guard

The pipeline runner (`/usr/local/gwen-pipeline/runner.py`, source
`~/workspace/gwen/pipeline/runner.py`) confines student SQL to the
students' own copies (`gwen_lab_rtheory`, `gwen_lab_bible`,
`gwen_training`). The guard was originally `requested_by == "gwen"`;
when Dee joined it was extended to a `STUDENTS` constant — without
that, a new student's jobs would silently bypass the own-copies
rule. It now reads `STUDENTS = ("gwen", "dee", "quinn", "dex")`
(2026-12-24; `dex` was confined in advance of his enrollment, which
completed later the same day).
Verified live 2026-12-14: job 55804 (dee → live db `bible`) stored
the BLOCKED message; job 55805 (dee → `gwen_training`) ran
normally. Verified live 2026-12-24: jobs 58467/58469 (quinn/dex →
`bible`) BLOCKED; jobs 58468/58470 (quinn/dex → `gwen_training`)
done.

## SQL in the curriculum and the knowledge base (2026-12-24, Kit's order)

Trigger: in her first self-directed session Gwen tried to search
`manual.knowledge_facts` with `WHERE topic OR key_terms` and hit
"argument of OR must be type boolean" — she had no SQL reference to
consult and no SQL practice in the rotation. Kit ordered both
halves fixed the same day:

- **Reference**: the knowledge dataset gained a third domain,
  `sql` — 48 facts (gwen-knowledge-v2) sourced from the PostgreSQL
  documentation (PostgreSQL License), covering the WHERE clause and
  Boolean operands, comparison operators, string quoting, LIKE /
  ILIKE, AND/OR precedence, aggregates and GROUP BY, JOIN … ON,
  ORDER BY / LIMIT, the INSERT shape, information_schema, and what
  the common psql errors (42P01, 42703, 42804, 42601) mean. They
  live in `manual.knowledge_docs` / `manual.knowledge_facts`
  alongside the networking and sysadmin facts, each with its
  verbatim supporting quote. A self-directed "study the knowledge
  dataset" choice can now land on SQL itself.
- **Curriculum**: four SQL practice tasks joined the manual
  rotation (migration `~/workspace/gwen/manual/sql_curriculum_2026-12-24.sql`,
  applied as pipeline job 58505): `sql-search-facts-1` (ILIKE
  search of the knowledge facts with OR between two comparisons),
  `sql-filtered-count-1` (COUNT with the same two conditions joined
  by AND, then by OR, on `gwen_lab_bible.words`),
  `sql-join-1` (theorems JOIN theorem_deps ON equality in
  `gwen_lab_rtheory`), and `sql-schema-1` (list a table's columns
  from information_schema.columns — the schema-discovery skill
  behind the variation ladder's schema re-ask). Each is ≤2
  executable steps plus the standard templated report step. Live
  manual totals after the migration: **35 tasks, 115 steps**.

## Adding another student

1. Pull the model in the distro's Ollama.
2. Add an entry to `pipeline/students.json` (name, model,
   requested_by, reported_by, and an `enrolled` date — the id key
   is the student id). The `enrolled` date drives the roster-growth
   seam rule: log-derived turns are computed as of the last log
   entry's date, so the newcomer joins the rotation from the next
   full pass instead of displacing a turn already passed.
3. Add the new `requested_by` to `STUDENTS` in `runner.py`, redeploy
   it to `/usr/local/gwen-pipeline/runner.py`, and restart the
   `gwen-pipeline` supervisor program. **Do not skip this step** —
   an unlisted student identity is not covered by the own-copies
   guard.
4. Create the student's James mailbox and artifact_ledger actor
   (the 2026-12-24 pattern: password in the host secrets file,
   WebAdmin PUT, IMAP login verified).
5. Re-run the guard probe for the new identity (stage a SQL job
   against `bible`; the stored result must be the BLOCKED message),
   then a smoke ask with `--student <id>` on a driver.
No other changes are needed: rotation, pairing, classmate notes,
ledger tagging, memory sessions, and report filing are all driven
by the roster.

## Known risks

- **R1 reasoning text**: DeepSeek R1 distills can emit long
  chain-of-thought (possibly `<think>`-wrapped) before answering.
  The drivers extract code from fenced blocks, so reasoning prose
  around a block is tolerated, but reasoning text *inside* the
  extraction path — or a reply that never reaches a code block —
  grades as a mechanical failure (no-code / ask-failed), same as for
  Gwen. First contact (2026-12-14 smoke prompts) showed no
  think-block leakage into Ollama's `response` field and fast,
  clean-format replies; watch Dee's early sessions for this anyway.
- Dee is a genuine beginner at roughly Gwen's level (first lookup
  attempt: MySQL backticks, an unconditioned JOIN, a claimed but
  absent WHERE filter). FAILED sessions and PROGRAM_MISMATCH cycles
  are expected and are not build defects.
