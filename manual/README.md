# Gwen's Manual — the task-manual database

Built 2026-12-08 (Kit approved the build in the Lampy — Gwen chat).
Version 1: inspect-and-report tasks only. No checklist in this manual
restarts, deletes, or changes anything.

## What this is

A database Gwen consults **before** doing any job:

1. **Look up** the task's instructions.
2. **Follow** the checklist, step by step, in order.
3. **Report back**, one report row per step, quoting what she actually
   observed.

The standing instruction itself is a task in the manual: `protocol`.
Any instruction given to Gwen should start with: *"Follow the protocol
task in the manual, then do task `<task_id>`."*

## Where it lives

- Database: `gwen_training` on Lampy PostgreSQL (127.0.0.1:5432) —
  inside the set of databases the calculation-pipeline runner allows
  Gwen's SQL jobs to touch.
- Schema: `manual`
- Source of truth / re-runnable seed: `schema.sql` in this directory
  (DDL is `IF NOT EXISTS`, seeds are upserts; it never drops or
  truncates `manual.reports`).

## Tables

| Table | Columns | Meaning |
|---|---|---|
| `manual.tasks` | `task_id` (PK), `title`, `purpose`, `when_to_use`, `risk_level`, `created_at` | One row per task. |
| `manual.steps` | `task_id` (FK), `step_no`, `instruction`, `expected`, `on_fail`; PK (`task_id`, `step_no`) | The checklist. `expected` = what a correct observation looks like. `on_fail` = what to do instead of improvising. |
| `manual.reports` | `report_id` (serial PK), `task_id` (FK), `step_no`, `observation`, `reported_by`, `reported_at` | Gwen's report-back rows: one per step, quoting real output, or `NOT OBSERVED`. |

## The one lookup pattern (the only one Gwen needs)

```sql
SELECT t.task_id, t.title, s.step_no, s.instruction, s.expected, s.on_fail
FROM manual.tasks t
JOIN manual.steps s ON s.task_id = t.task_id
WHERE t.task_id = '<task_id>'
ORDER BY s.step_no;
```

To list what tasks exist:

```sql
SELECT task_id, title FROM manual.tasks ORDER BY task_id;
```

## The report-back pattern

One INSERT per completed step, run as a writable SQL job against
`gwen_training` (context `writable=true`):

```sql
INSERT INTO manual.reports (task_id, step_no, observation, reported_by)
VALUES ('<task_id>', <step_no>, '<exactly what was observed>', 'gwen');
```

Rules (also in the `protocol` task): quote real output; if nothing was
observed, the observation is `NOT OBSERVED`; never write a value that
was not seen. If a step fails, stop and report the failure — do not
improvise.

## Seeded tasks (v1)

| task_id | Title |
|---|---|
| `protocol` | The standing protocol: look up, follow, report |
| `check-supervisor-services` | Check supervisor service status |
| `check-james-mail` | Check the James mail server is up |
| `check-pipeline-queue` | Check pipeline queue depth |
| `check-disk-usage` | Check disk usage |
| `check-service-log-errors` | Check a service's recent log errors |
| `check-postgres` | Check PostgreSQL is answering and list the lab databases |
| `check-ollama` | Check Ollama is answering and the gwen model is present |
| `check-recent-failures` | Count and name recent failed pipeline jobs |

Every command and query in these checklists was run against the live
distro/database at build time (2026-12-08) and produced the shape its
`expected` text describes.

## Seeded tasks (v2 expansion, 2026-12-08)

Added when training switched to the manual (Kit's order, 2026-12-08).
Same rules: inspect-and-report only, every procedure verified live
before seeding. Seed SQL: the v2 section at the end of `schema.sql`
(also kept separately as `seed_v2.sql`).

| task_id | Title |
|---|---|
| `check-httpd` | Check the Apache web server is answering |
| `check-postgres-activity` | Check PostgreSQL connection activity |
| `check-lab-rtheory-counts` | Check the R Theory lab copy counts |
| `check-lab-bible-counts` | Check the Bible lab copy counts |
| `check-memory-usage` | Check memory usage |
| `check-supervisor-program-list` | List the supervisor programs |
| `check-pipeline-runner` | Check the pipeline runner is alive |
| `check-ollama-models` | List the Ollama models |
| `check-james-ports` | Check all James ports are listening |
| `check-disk-usage-logs` | Check supervisor log directory size |
| `check-recent-restarts` | Find services restarted in the last day |
| `report-service-status-summary` | Report a combined service status summary |

Notes: `check-james-ports` records that port 1110 (POP3) was NOT
listening at seed time — the checklist asks for present/missing by
number, not an all-present assumption. A `check-gateway-health` task
was considered and dropped: no clean read-only local health endpoint
for the MCP gateway could be verified.

The live database also holds two tasks not seeded from this file —
`use-lampy-connector-read` and `use-lampy-connector-write` (GPT's
connector lessons, added 2026-12-08). Live counts after the v2 seed:
23 tasks, 86 steps.

## Retool (2026-12-18, Kit approved all six changes)

Migration: `retool_2026-12-18.sql` in this directory (applied once as
pipeline job 56876, committed clean; build record:
`~/workspace/gwen/training/RETOOL_2026-12-18.md`). It supersedes the
rows below — re-running `schema.sql` wholesale would re-create the
three original long tasks, so treat the migration as part of the
seed history.

- **Long tasks split.** `use-lampy-connector-read` (7 steps),
  `use-lampy-connector-write` (8), and `check-lampy-service-health`
  (6, Gemini's task) were replaced by split tasks of at most 3
  executable steps each, original step text preserved verbatim:
  `use-lampy-connector-read-1/-2/-3`, `use-lampy-connector-write-1/-2/-3`,
  `check-lampy-service-health-1/-2`. Each split ends with the standard
  report step. The 9 historical report rows filed against the two
  originals that had any (write: 2, health: 7) were archived to
  `manual.reports_archive_20261218` first — the `manual.reports`
  foreign key is NO ACTION, so the task rows could not be deleted
  while live rows referenced them. `use-lampy-connector-read` had no
  report rows.
- **Literal templates where honest.** Steps whose content is a query
  shape carry the literal template (the information_schema inspection
  shapes in read-1 step 2; the one-statement DML + read-back shapes
  in write-1 step 2). Steps that name Lampy *connector tools*
  (svc_probe, pg_query/pg_write as gateway tools, fs_*, inbox_*,
  catalog_*, exec_run) have no command-line literal — those steps now
  carry a retool note saying so and forbidding invented command
  names (the observed failure mode was students running e.g.
  `svc_probe` as a program: FileNotFoundError).
- **Report templates everywhere.** Every task's report step now
  includes the literal template `INSERT INTO manual.reports
  (task_id, step_no, observation, reported_by) VALUES ('<task_id>',
  <step_no>, '<observation quoting the step output>', '<your
  reported_by name>');` with a copy-the-names-exactly rule (the
  observed failure mode was invented table/column names in the
  report INSERT).
- **Report drills.** `report-drill-1` and `report-drill-2`: one easy
  count query (manual.tasks count; gwen_lab_bible.words count) plus
  the templated report step — report mechanics practiced on their own.

Live counts after the retool: **31 tasks, 104 steps** (verified by
read-back 2026-12-18).

## SQL curriculum (2026-12-24, Kit's order)

Migration: `sql_curriculum_2026-12-24.sql` in this directory
(applied once as pipeline job 58505, clean COMMIT). Trigger: Gwen's
first self-directed session failed on `WHERE topic OR key_terms`
("argument of OR must be type boolean") — SQL itself was not yet
practiced in the rotation. Four practice tasks, each at most 2
executable steps plus the standard templated report step, all
runnable on the students' own copies:

| task_id | Title |
|---|---|
| `sql-search-facts-1` | SQL practice 1: search the knowledge facts with ILIKE and OR |
| `sql-filtered-count-1` | SQL practice 2: filtered counts with AND and OR |
| `sql-join-1` | SQL practice 3: join theorems to their dependencies |
| `sql-schema-1` | SQL practice 4: list a table's columns from information_schema |

Every table, column and expected count in the steps was verified
against the live lab/training schemas before the migration was
written (pipeline jobs 58482–58491): `words` chapter=1 AND verse=1
→ 7, chapter=1 OR verse=1 → 932; `theorems JOIN theorem_deps`
→ 199 rows. The companion reference material — 48 SQL facts from
the PostgreSQL documentation — lives in the knowledge dataset
(`manual.knowledge_facts`, domain `sql`; see
`~/workspace/gwen/knowledge/README.md`).

Live counts after the migration: **35 tasks, 115 steps** (verified
by read-back 2026-12-24).

## End-to-end test (2026-12-08)

A read-only SQL job staged through `pipeline_client.py` performed the
canonical lookup for `check-james-mail` against `gwen_training`; the
returned rows matched a direct psql lookup of the same query. Job id
and stored result are recorded in `~/memory/2026-12-08.md`.
