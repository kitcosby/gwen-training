Living document — update these diagrams when adding features.

# gwen-training — Architecture

Training materials and system for the **class of four** — **Gwen**
(`gwen:latest`), **Dee** (`deepseek-r1:1.5b`), **Quinn** (`qwen3:0.6b`,
Gwen's untuned parent base) and **Dex** (`dex:latest`, DeepSeek R1
distill 1.5B Q4_K_M) — Kit's Lampy
administrator trainees (Lampy home-server stack: PostgreSQL/TimescaleDB,
Apache HTTPD, Apache James mail server, supporting services). The repo
is curriculum, lesson files, and prompts. The training system's store
of record is not in this repo: it is the PostgreSQL database
**`gwen_training`** on Lampy, which holds the `manual` schema
(tasks/steps), `manual.reports`, and `calc_jobs` (see §3).

## Current status (2026-12-24)

Training is **LIVE**. The class of four — Gwen, Dee, Quinn and Dex,
collaborative, same manual — is running under the manual as extended
by the 2026-12-24 SQL curriculum (**35 tasks / 115 steps**; the
2026-12-18 retool's 31 tasks / 104 steps are superseded as the current
totals): manual sessions, the study group (2 h cron cadence), and the
verification rotation are all in force. Quinn and Dex were enrolled
2026-12-24 (Kit's order; OBSERVED in `training/CLASS.md` at HEAD).
Two datasets built 2026-12-23/24 are now part of the system: the
**knowledge dataset** (220 sourced facts from 48 source documents —
networking 94, sysadmin 78, SQL 48 — each fact carrying a
machine-verified verbatim supporting quote) and the **fine-tune
dataset** `gwen-sft-v1` (382 verified examples; unverified model
output never becomes training data). A metrics dossier and the white
paper draft *Training Small Local Language Models as
System-Administrator Verifiers* were added 2026-12-24. `gwen:latest`
is present in the checked live Ollama model list (SAD §4.7, CHECKED
2026-12-18). The 2026-09-28 paused status (Ollama flaky, Lesson 3
paused at turn 14) is superseded.

**Revision 2026-12-26 (diagram maintenance, ERD → DFD → context):**
the class-of-two diagrams below were extended to the class of four,
the manual totals updated, and the knowledge and fine-tune datasets
added as stores/entities (D3/D4 in §2; KNOWLEDGE_FACT and
FINETUNE_EXAMPLE in §3), grounded in the 2026-12-24 commits at HEAD
`8a06501b` (CLASS.md, manual, knowledge and fine-tune commits).

## 1. Context diagram (level 0)

```mermaid
flowchart
    E1["Kit"]
    E2["Muse"]
    E3["Approved doc sources"]
    E4["Gwen (gwen:latest)"]
    E5["Dee (deepseek-r1:1.5b)"]
    E11["Quinn (qwen3:0.6b)"]
    E12["Dex (dex:latest)"]
    E6["Ollama model host"]
    E7["Calc pipeline: pipeline_client.py, calc_jobs, gwen-pipeline worker"]
    E8[("PostgreSQL gwen_training: manual schema, manual.reports, calc_jobs")]
    E9["Apache James mail (gwen@lampy.taila7a335.ts.net)"]
    E10["Lampy stack"]
    SYS("Gwen training system — class of four")
    E1 -->|"curriculum, requests, and mail instructions (kit@)"| SYS
    SYS -->|"run results and reports by mail"| E1
    E2 -->|"process explanations; mail instructions (claude@)"| SYS
    E3 -->|"reference material"| SYS
    SYS -->|"manual tasks and study-group problems"| E4
    SYS -->|"manual tasks and study-group problems"| E5
    SYS -->|"manual tasks and study-group problems"| E11
    SYS -->|"manual tasks and study-group problems"| E12
    E4 -->|"drafts, step work, and reports"| SYS
    E5 -->|"drafts, step work, and reports"| SYS
    E11 -->|"drafts, step work, and reports"| SYS
    E12 -->|"drafts, step work, and reports"| SYS
    E4 <-->|"study-group exchange: one drafts, the other reports"| E5
    E4 -->|"model prompts"| E6
    E5 -->|"model prompts"| E6
    E11 -->|"model prompts"| E6
    E12 -->|"model prompts"| E6
    E6 -->|"generated responses"| SYS
    SYS -->|"calc/training jobs (wolfram, python, sage, sql)"| E7
    E7 -->|"stored results, execution-graded verdicts"| SYS
    SYS -->|"manual lookups, report rows, job staging"| E8
    E8 -->|"tasks, steps, classmate notes, job status and results"| SYS
    E7 -->|"jobs staged and claimed"| E8
    SYS -->|"check own inbox; reports by mail"| E9
    E9 -->|"instructions only From kit@ / claude@"| SYS
    E4 -->|"supervised admin work (inspect-and-report)"| E10
    E5 -->|"supervised admin work (inspect-and-report)"| E10
    E11 -->|"supervised admin work (inspect-and-report)"| E10
    E12 -->|"supervised admin work (inspect-and-report)"| E10
```

## 2. Level-1 data flow diagram

```mermaid
flowchart
    E1["Kit"]
    E2["Muse"]
    E3["Approved doc sources"]
    E4["Gwen (gwen:latest)"]
    E5["Dee (deepseek-r1:1.5b)"]
    E11["Quinn (qwen3:0.6b)"]
    E12["Dex (dex:latest)"]
    E6["Ollama model host"]
    E7["gwen-pipeline worker"]
    E8["Apache James mail"]
    E9["Lampy stack"]
    P1("1.0 Author curriculum and manual")
    P2("2.0 Run manual sessions")
    P3("3.0 Study-group exchange")
    P4("4.0 Verify rotation")
    P5("5.0 Execute calc jobs via pipeline")
    P6("6.0 Mail-first coordination")
    D1[("D1 Lesson files (this repo)")]
    D2[("D2 PG gwen_training: manual.tasks, manual.steps, manual.reports, calc_jobs")]
    D3[("D3 Knowledge dataset — 220 sourced facts, 48 source documents (this repo, knowledge/)")]
    D4[("D4 Fine-tune dataset — gwen-sft-v1, 382 verified examples (this repo, finetune/)")]
    E1 -->|"training plan"| P1
    E2 -->|"process explanations"| P1
    E3 -->|"approved sources"| P1
    P1 -->|"curriculum plus lessons"| D1
    P1 -->|"manual tasks and steps"| D2
    P1 -->|"sourced facts with verbatim supporting quotes"| D3
    D3 -->|"reference facts for lessons and study"| P1
    P1 -->|"verified training examples only"| D4
    D2 -->|"task and step lookup, classmate notes"| P2
    P2 -->|"student prompt"| E6
    E6 -->|"response for Gwen or Dee"| P2
    P2 -->|"step work by Gwen or Dee"| E9
    P2 -->|"one report row per step (manual.reports)"| D2
    E4 -->|"draft program or SQL"| P3
    E5 -->|"report from stored output"| P3
    E5 -->|"draft program or SQL"| P3
    E4 -->|"report from stored output"| P3
    P3 -->|"drafted job, drafter's requested_by"| P5
    P4 -->|"verification job"| P5
    P2 -->|"step job"| P5
    P5 -->|"job staged via pipeline_client.py"| D2
    D2 -->|"staged job claimed"| E7
    E7 -->|"stored result and exit_info, execution-graded"| D2
    D2 -->|"real stored output"| P3
    D2 -->|"job result"| P4
    P4 -->|"verified results"| E1
    P4 -->|"next task in rotation"| P2
    E8 -->|"own-inbox instructions, From kit@ / claude@ only"| P6
    P6 -->|"session and study assignments"| P2
    P6 -->|"reports by mail"| E8
    E8 -->|"gwen@lampy.taila7a335.ts.net"| E4
    E11 -->|"draft program or SQL"| P3
    E12 -->|"draft program or SQL"| P3
    E11 -->|"report from stored output"| P3
    E12 -->|"report from stored output"| P3
```

Notes on the flows: Quinn and Dex run the same manual, study and verification flows as Gwen and Dee (drawn explicitly in §1; in §2 their study-group flows are drawn and their manual-session flows are the E4/E5 flows by roster equivalence — OBSERVED, `training/CLASS.md`). The runner's own-copies guard confines every student (gwen, dee, quinn, dex) to their own database copies (OBSERVED, 2026-12-24 pipeline commit). `pipeline_client.py` (on Muse's VM) stages jobs
into `calc_jobs`; the `gwen-pipeline` supervisor worker claims and
executes them (kinds wolfram / python / sage / sql), guarded by
`requested_by` (the runner confines student SQL to the students' own
copies), and verdicts are graded from real execution output. Ollama
remains the model host for Gwen and Dee themselves; the direct
`gwen_ask.py` prompt POST is not the calc/training execution route.

## 3. Entity–relationship diagram

The persistent data model is the PostgreSQL database `gwen_training`
(manual schema and `calc_jobs` below, at entity level, from
`~/workspace/gwen/manual/schema.sql` and the pipeline sources).
Lesson files in this repo are curriculum documents, not the store of
record; lesson-run evidence is recorded in `manual.reports`.

```mermaid
erDiagram
    TRAINEE ||--o{ MANUAL_REPORTS : files
    TRAINEE ||--o{ CALC_JOBS : requests
    REFERENCE_SOURCE ||--o{ KNOWLEDGE_FACT : supports
    KNOWLEDGE_FACT }o--o{ LESSON : informs
    FINETUNE_EXAMPLE }o--o{ LESSON : derived_from
    MANUAL_TASKS ||--o{ MANUAL_STEPS : has
    MANUAL_TASKS ||--o{ MANUAL_REPORTS : receives
    TRAINEE {
        string student_id PK
        string name
        string model
        string requested_by
        string reported_by
    }
    MANUAL_TASKS {
        string task_id PK
        string title
        string purpose
        string when_to_use
        string risk_level
        timestamp created_at
    }
    MANUAL_STEPS {
        string task_id PK_FK
        int step_no PK
        string instruction
        string expected
        string on_fail
    }
    MANUAL_REPORTS {
        int report_id PK
        string task_id FK
        int step_no
        string observation
        string reported_by
        timestamp reported_at
    }
    CALC_JOBS {
        int id PK
        string kind
        string payload
        string context
        string requested_by
        string status
        string result
        string exit_info
        timestamp created_at
        timestamp claimed_at
        timestamp finished_at
        timestamp reported_at
    }
    KNOWLEDGE_FACT {
        int fact_id PK
        string domain
        string statement
        string supporting_quote
        string source_document
    }
    FINETUNE_EXAMPLE {
        int example_id PK
        string prompt
        string verified_response
        string verification_source
    }
    LESSON }o--o{ REFERENCE_SOURCE : cites
    LESSON {
        int lesson_number PK
        string title
        string status
        string objectives
    }
    REFERENCE_SOURCE {
        string name PK
        string url
        string kind
    }
```

Relationships: `manual.steps.task_id` and `manual.reports.task_id`
are foreign keys to `manual.tasks(task_id)` (steps' primary key is
`(task_id, step_no)`; reports' is `report_id`). `calc_jobs` has no
foreign key: `requested_by` / `reported_by` are the student identity
strings (`gwen` / `dee` / `quinn` / `dex`) from the class roster, shown as logical
relationships above. The LESSON / REFERENCE_SOURCE entities remain
document types in this repo, as before.

## Grounding notes

- OBSERVED: 11 files on `main` — `README.md`, `LICENSE`,
  `00-curriculum.md`, `01-what-is-a-workflow.md`,
  `02-lesson-workflow-draft.md`, `03-mail-server-lesson.md`,
  `04-text-diagrams-lesson.md`, `lesson1-prompt.md`,
  `smoke-prompt.txt`, `gwen_ask.py`, `docs/architecture.md`.
- OBSERVED: README's training rule — Muse explains the process, the
  trainee does the work, procedures are looked up in approved
  references, and completion evidence is recorded honestly as
  proved/verified, tried, or failed.
- OBSERVED: approved sources (README) — local reference library
  (PostgreSQL 16 docs PDF, Debian Administrator's Handbook PDF) and
  official docs (`https://httpd.apache.org/docs/2.4/`,
  `https://james.apache.org/`, MicrosoftDocs GitHub sources).
- OBSERVED (SAD §4.7, CHECKED live 2026-12-18): Ollama on :11434 lists
  `deepseek-r1:1.5b` ("Dee"), `qwen3:0.6b`, `gwen:latest` ("Gwen"), and
  `nomic-embed-text:latest`. The 2026-09-28 paused status is
  superseded.
- OBSERVED (class record, `CLASS.md`; roster
  `~/workspace/gwen/pipeline/students.json`): the class of two is Gwen
  (`gwen:latest`, `requested_by`/`reported_by` `gwen`) and Dee
  (`deepseek-r1:1.5b`, `requested_by`/`reported_by` `dee`) —
  collaborative, same manual, no comparative scoring. Study group
  (`study_driver.py`, cron `gwen-study-group`, every 2 h): one student
  drafts a program/SQL, it runs in the calc pipeline under the
  drafter's own `requested_by`, the other reports from the real stored
  output; roles swap every graded session.
- OBSERVED (GitHub main, 2026-12-24 commits at HEAD `8a06501b`): nine commits landed the current repo in bulk — pipeline (drivers, runner, clients, queue keeper, student roster; own-copies guard confining gwen/dee/quinn/dex to their own database copies), manual database (schema, seed, retool and SQL-curriculum migrations; **35 tasks / 115 steps** as of the 2026-12-24 SQL curriculum), knowledge dataset (220 sourced facts, 48 source documents; networking 94, sysadmin 78, SQL 48; each with a machine-verified verbatim supporting quote), fine-tune dataset (`gwen-sft-v1`: 382 verified examples; unverified model output never becomes training data), training documentation (CLASS.md — class of four — pedagogy v2, retool, variation ladder, driver-hardening records), the metrics dossier (2026-12-24) and the white paper draft with its author affiliation (independent researcher; WSU alumnus).
- OBSERVED (`training/CLASS.md` at HEAD): the roster is `gwen` (`gwen:latest`, Kit's fine-tune of Qwen3-0.6B), `dee` (`deepseek-r1:1.5b`), `quinn` (`qwen3:0.6b`, Gwen's untuned parent base; enrolled 2026-12-24, Kit's order) and `dex` (`dex:latest`, DeepSeek R1 distill 1.5B Q4_K_M); each student's `requested_by`/`reported_by` string is its roster id, and each has its own database copy. James mailboxes for Quinn and Dex are recorded in the main memory (2026-12-24 enrolment), not re-verified from this repo this run.
- OBSERVED (retool record, 2026-12-18): the manual totals **31 tasks /
  104 steps** after the retool (was 24 / 92); `manual.reports` held
  98 live rows plus 9 archived rows at verification.
- OBSERVED (`~/workspace/gwen/manual/schema.sql`): `manual.tasks`
  (`task_id` PK, title, purpose, when_to_use, risk_level, created_at),
  `manual.steps` (`task_id` FK + `step_no`, instruction, expected,
  on_fail; PK `(task_id, step_no)`), `manual.reports` (`report_id`
  serial PK, `task_id` FK, step_no, observation, reported_by,
  reported_at). Classmate notes: drivers surface the most recent
  prior `manual.reports` rows for a (task_id, step_no) — from any
  student — in the next student's step prompt.
- OBSERVED (SAD §4.8; `pipeline_client.py`, `runner.py`):
  `pipeline_client.py` on Muse's VM inserts into `calc_jobs`
  (kind, payload, context, requested_by); the `gwen-pipeline`
  supervisor worker claims staged jobs and stores status, result,
  exit_info, and finished_at (kinds wolfram / python / sage / sql;
  statuses include staged / running / done / failed). Client exit 3 =
  TRANSPORT_ERROR. CHECKED live 2026-12-18: 52,838 done / 4,174 failed.
  The runner guard confines student SQL (`requested_by` in
  gwen / dee) to the students' own copies (`gwen_lab_rtheory`,
  `gwen_lab_bible`, `gwen_training`).
- OBSERVED (SAD §4.5): Apache James is LIVE with seven accounts (kit,
  muse, gpt, gwen, gemini, grok, claude) on domain
  lampy.taila7a335.ts.net, tailnet-only. Gwen's address is
  `gwen@lampy.taila7a335.ts.net` — the earlier `gwen@localhost` lesson
  framing is stale. The mail-first protocol (2026-12-09): check own
  inbox, take instructions only From kit@ / claude@, verify from
  source, report by mail.
- OBSERVED: `gwen_ask.py` POSTs a prompt file to
  `http://localhost:11434/api/generate` with `{"model": "gwen:latest",
  "stream": False}` — it remains a prompt helper against the Ollama
  model host; it is not the calc pipeline route drawn in §1–§2.
- INFERRED: none for the rebuilt sections — every actor, store, and
  flow above is taken from the SAD, the class/retool records, the
  manual schema, or the pipeline sources named here.
