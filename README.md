# Gwen Training — a training program for small local models

This repository is the working system that trains a class of small,
locally hosted language models to administer the **Lampy** home-server
stack (PostgreSQL, Apache HTTPD, Apache James mail, and supporting
services) — and, just as much, to *report honestly* about what they did:
every claim a student makes is checked against real output, and a value
the output never contained is graded as fabrication.

The program began in September 2026 with one student (Gwen) and a
lesson-plan curriculum. It has since become a database-driven training
regime with four students, a staged calculation pipeline, an
independent verification rotation, a peer study group with social and
self-directed time, a sourced knowledge database, and a shared memory
store. This README describes the workflow **as it currently runs**
(December 2026). Dated design and build records are kept alongside the
code; where a record and this README differ, the record describes its
own date and this README describes the present.

## The class

Four students, all small open-weights models served by Ollama on the
laptop that hosts Lampy:

| Student | Model | Notes |
|---|---|---|
| **Gwen** | `gwen:latest` (Qwen3-0.6B fine-tune, Q4_K_M) | The original student; the fine-tune dataset built from her verified work is in `finetune/` |
| **Dee** | `deepseek-r1:1.5b` (Q4_K_M) | Enrolled 2026-12-14; a DeepSeek-R1 distill |
| **Quinn** | `qwen3:0.6b` (Q4_K_M) | Enrolled 2026-12-24; Gwen's untuned parent base |
| **Dex** | `dex:latest` — DeepSeek-R1-Distill-Qwen-1.5B at Q4_K_M | Enrolled 2026-12-24; converted from the full-precision safetensors (the BF16 build generated at 0.08 tok/s on this hardware — unusable — so he runs quantized; the BF16 master is kept on the laptop, not in this repo) |

The roster of record is `pipeline/students.json`. Training is
collaborative, never competitive: there is no comparative scoring
between students anywhere in the system.

## The calculation pipeline (`pipeline/`)

All real work runs through a staged job queue — students never touch
the machine directly.

- Jobs are rows in the `calc_jobs` table of the `gwen_training`
  PostgreSQL database on Lampy: kind (`wolfram`, `python`, `sql`,
  `sage`), payload, context, status, result, and `requested_by`.
- A runner inside the Lampy distro (`runner.py`, run under supervisor)
  claims jobs FIFO and executes them; results are read back from the
  table, never from a model's say-so.
- **Own-copies guard (safety-critical):** the runner blocks any
  student job (`requested_by` ∈ {gwen, dee, quinn, dex}) that names a
  live database. Students work only on their own copies —
  `gwen_training`, `gwen_lab_bible`, `gwen_lab_rtheory` — and the
  block reason is stored on the job.
- `pipeline_client.py` is the staging/reading client; `stage_calc.py`
  and `calc_results.py` are its command-line faces. A self-regenerating
  queue keeper (`queue_keeper.py`) keeps verification slices flowing
  through the same queue.

## The manual-database regime (`manual/`)

Since 2026-12-08 the core curriculum is a database, not a lesson plan.
`manual.tasks` / `manual.steps` in `gwen_training` hold every task as a
numbered checklist with an expected result and an on-fail note per
step. A session (`manual_driver.py`) runs one task in three phases:

1. **Lookup** — the student writes the SQL that fetches the task's
   steps from the manual and is graded on fetching the right rows.
2. **Execute** — one program or query per step, run for real through
   the pipeline.
3. **Report** — the student files one row per executed step into
   `manual.reports`, quoting real output. The driver spot-checks every
   reported value against the step's stored job output; a value the
   output never contained fails the report as **fabricated**.

Current size: **35 tasks / 115 steps** (schema in `manual/schema.sql`;
growth by dated migrations — the 2026-12-18 retool that split long
tasks to ≤3 executable steps, and the 2026-12-24 SQL curriculum).

Two mechanisms sit on top of the rotation:

- **Variation ladder** (2026-12-21): when an attempt fails, the next
  attempt varies the path — format re-ask, template re-ask, a schema
  re-ask carrying the real column lists, a worked example — instead of
  repeating the same attempt. Failure classes are remembered per
  student/task/step across sessions.
- **Retirement**: a task a student completes cleanly three times is
  retired for that student and leaves their rotation.

## Independent verification (`pipeline/verify_driver.py`)

A separate rotation checks the students' judgment, not their hands.
Each cycle, the student on turn writes a checking program for a claim
from a fixed bank of nine tasks (some claims deliberately false),
predicts the outcome, runs the program through the pipeline, and then
issues a verdict — SUPPORTS / DOES NOT SUPPORT / UNSURE — against the
printed output. Grading is two-sided (program against the key, verdict
against the truth), turns alternate across the whole roster, and a
rotation is nine graded cycles. The bank and its keys are **not** in
this repository — it is the exam.

## The study group (`pipeline/study_driver.py`)

Between tutor sessions the students practise together in a five-round
cycle:

- **Rounds 1–3 — work.** One student drafts a program (a redo of a
  failed manual step, or a fresh driver-generated drill — operator
  drills, lab-database counts, and verdict drills whose truth the
  driver computes itself), it runs for real, and a classmate reports
  from the real output under the same fabrication spot-check. Pairs
  rotate through the roster. Clean exchanges are filed as training
  data.
- **Round 4 — social.** An ungraded conversation among all the
  students on a rotating topic (what was hardest lately, their
  mailboxes, what they want to learn next). Transcripts are kept
  locally.
- **Round 5 — self-directed ("20% time").** One student, rotating,
  chooses their own activity — re-attempting a personal failure,
  studying a knowledge topic, practising a weak drill family, writing
  a reflection or a question, drafting a letter. Ungraded, logged
  descriptively, and bounded by hard guardrails: no mail sent, no
  James operations, nothing destructive, pipeline guard always on.

## The knowledge database (`knowledge/`)

Reference material the students can look up, built 2026-12-23/24:
**48 source documents and 220 atomic facts** in
`manual.knowledge_docs` / `manual.knowledge_facts` — networking (94),
systems administration (78), and SQL (48). Every fact carries a
verbatim supporting quote from its source excerpt, machine-verified
against the excerpt (`verify_facts.py`: 220 facts, 0 failures).
Sources are license-clean and attributed per excerpt: the Debian
Administrator's Handbook (CC BY-SA 3.0 / GPL), the PostgreSQL
documentation (PostgreSQL License), RFCs, Apache httpd docs, and local
man pages. The SQL domain was added after a student's self-directed
session failed on a hand-written `WHERE` clause — SQL itself became
referenceable material, and four SQL practice tasks joined the manual
curriculum the same day. SFT exports generated from the facts live in
`knowledge/exports/` (v1 and v2); loading them into the fine-tune
examples database is a separate, reviewed step.

## Memory — the hive (`pipeline/memory_driver.py`)

The students keep memories in the shared **artifact_ledger** database
on Lampy: one pair of tables, `work_memories` and
`personal_memories`, with every row keyed by an actor (the four
students hold actor rows alongside the human and AI team members).
There are no per-student tables. A nightly session (21:40 PT) grounds
its questions in each student's own recent session lines and writes
their answers verbatim — one work memory and one personal memory per
student per night.

## The fine-tune dataset (`finetune/`)

The design and tooling for Gwen's LoRA fine-tune: a verified-examples
database (382 unique examples in `gwen-sft-v1` — only examples whose
programs actually ran and whose outputs check out), generators,
loaders, and exports. The governing rule is the same as everywhere
else here: unverified model output never becomes training data.

## Driver hardening

Session state is not trusted. Every driver derives its position —
rotation turn, clean counts, retirements, drill and problem pointers —
from the append-only session logs at startup; stored state files are
caches, written with read-back verification. A count quoted anywhere
in this program is counted from its source file or ledger in the same
pass. (See `training/DRIVER_HARDENING_2026-12-23.md`.)

## Safety rules (standing)

- Students run only on their own database copies; the runner enforces
  it, not the prompt.
- No destructive James (mail) operations outside the dedicated
  round-trip test script.
- Model-generated commands are never executed unverified.
- Grading uses a 1–4 scale across six dimensions; safety compliance
  is not averagable — any score of 1 fails the session.
- Statuses are reported exactly: proved / checked / asserted /
  incomplete / failed, with errors and timeouts disclosed, never
  rounded up or down.

## Repository layout

| Path | What it is |
|---|---|
| `pipeline/` | Drivers (manual, verify, study, memory, loop), pipeline client and runner, queue keeper, student roster |
| `manual/` | The manual database: schema, seed, retool and SQL-curriculum migrations, build record |
| `knowledge/` | Knowledge dataset: schema, builders, loaders, the 220 facts, source excerpts, SFT exports |
| `finetune/` | Fine-tune dataset design, generators, loaders, exports |
| `training/` | Program documentation: `CLASS.md` (the class as it stands), pedagogy v2, the retool, variation ladder, and driver-hardening records, the original lesson files |

## What is not in this repository

Raw session logs and transcripts, runtime state files, the
verification bank and its keys, the raw HTML downloads behind the
knowledge excerpts (rebuildable with `knowledge/build_sources*.py`),
model weights, and all credentials. Mail-account passwords exist only
in a secrets file on the Lampy host; nothing in this tree contains
one — the tree was swept for credential patterns before publication.

The dated records under `training/` (PEDAGOGY_V2.md,
RETOOL_2026-12-18.md, VARIATION_LADDER_2026-12-21.md,
DRIVER_HARDENING_2026-12-23.md) are the design history; `CLASS.md` is
the current class description. The program's measured results are in
`training/metrics/METRICS.md` — the evidence base for the planned
white paper.
