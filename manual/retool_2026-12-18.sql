-- Gwen manual — 2026-12-18 retool migration (Kit approved all six changes)
-- Item 1: split use-lampy-connector-read (7 steps), use-lampy-connector-write
-- (8), check-lampy-service-health (6) into tasks of at most 3 executable
-- steps each, each ending with the standard report step. Original step
-- text is preserved verbatim (copied by INSERT ... SELECT); the retool
-- only appends notes/templates (item 2) and renumbers.
-- Item 3a: every existing report step gains the literal INSERT template.
-- Item 3b: report-drill-1 / report-drill-2 added.
-- The 9 historical report rows filed against use-lampy-connector-write (2)
-- and check-lampy-service-health (7) are archived to
-- manual.reports_archive_20261218 before the originals are deleted
-- (manual.reports.task_id FK is NO ACTION, so the task rows cannot be
-- deleted while live report rows reference them). use-lampy-connector-read
-- had no report rows.
-- NOT idempotent: run once, inside this transaction.

BEGIN;

-- ---------------------------------------------------------- item 1: split tasks
INSERT INTO manual.tasks (task_id, title, purpose, when_to_use, risk_level)
SELECT 'use-lampy-connector-read-1',
       'Use the Lampy connector for read-only inspection (part 1 of 3: choose the tool; inspect databases)',
       purpose || ' Split 2026-12-18 (retool): this task covers steps 1-3 of the former use-lampy-connector-read task.',
       when_to_use, risk_level
FROM manual.tasks WHERE task_id = 'use-lampy-connector-read';
INSERT INTO manual.tasks (task_id, title, purpose, when_to_use, risk_level)
SELECT 'use-lampy-connector-read-2',
       'Use the Lampy connector for read-only inspection (part 2 of 3: files and logs; the artifact catalog; the inbox)',
       purpose || ' Split 2026-12-18 (retool): this task covers steps 4-6 of the former use-lampy-connector-read task.',
       when_to_use, risk_level
FROM manual.tasks WHERE task_id = 'use-lampy-connector-read';
INSERT INTO manual.tasks (task_id, title, purpose, when_to_use, risk_level)
SELECT 'use-lampy-connector-read-3',
       'Use the Lampy connector for read-only inspection (part 3 of 3: the evidence report)',
       purpose || ' Split 2026-12-18 (retool): this task covers step 7 of the former use-lampy-connector-read task.',
       when_to_use, risk_level
FROM manual.tasks WHERE task_id = 'use-lampy-connector-read';

INSERT INTO manual.tasks (task_id, title, purpose, when_to_use, risk_level)
SELECT 'use-lampy-connector-write-1',
       'Use the Lampy connector for authorized changes (part 1 of 3: authorization; database writes; file edits)',
       purpose || ' Split 2026-12-18 (retool): this task covers steps 1-3 of the former use-lampy-connector-write task.',
       when_to_use, risk_level
FROM manual.tasks WHERE task_id = 'use-lampy-connector-write';
INSERT INTO manual.tasks (task_id, title, purpose, when_to_use, risk_level)
SELECT 'use-lampy-connector-write-2',
       'Use the Lampy connector for authorized changes (part 2 of 3: inbox; backups; service control)',
       purpose || ' Split 2026-12-18 (retool): this task covers steps 4-6 of the former use-lampy-connector-write task.',
       when_to_use, risk_level
FROM manual.tasks WHERE task_id = 'use-lampy-connector-write';
INSERT INTO manual.tasks (task_id, title, purpose, when_to_use, risk_level)
SELECT 'use-lampy-connector-write-3',
       'Use the Lampy connector for authorized changes (part 3 of 3: verify every change; exec_run)',
       purpose || ' Split 2026-12-18 (retool): this task covers steps 7-8 of the former use-lampy-connector-write task.',
       when_to_use, risk_level
FROM manual.tasks WHERE task_id = 'use-lampy-connector-write';

INSERT INTO manual.tasks (task_id, title, purpose, when_to_use, risk_level)
SELECT 'check-lampy-service-health-1',
       'Check Lampy service health with svc_probe (part 1 of 2: run the probe; TCP and HTTP sections)',
       purpose || ' Split 2026-12-18 (retool): this task covers steps 1-3 of the former check-lampy-service-health task.',
       when_to_use, risk_level
FROM manual.tasks WHERE task_id = 'check-lampy-service-health';
INSERT INTO manual.tasks (task_id, title, purpose, when_to_use, risk_level)
SELECT 'check-lampy-service-health-2',
       'Check Lampy service health with svc_probe (part 2 of 2: audit and watchdog sections; summary)',
       purpose || ' Split 2026-12-18 (retool): this task covers steps 4-6 of the former check-lampy-service-health task.',
       when_to_use, risk_level
FROM manual.tasks WHERE task_id = 'check-lampy-service-health';

-- ---------------------------------------------------------- item 3b: report drills (tasks)
INSERT INTO manual.tasks (task_id, title, purpose, when_to_use, risk_level) VALUES
('report-drill-1',
 'Report drill 1: count the manual tasks and file the report',
 'Practice the report mechanics on their own: run one easy count query, then file the report row using the exact INSERT template from the report step.',
 'Assigned in the rotation as report practice.',
 'low'),
('report-drill-2',
 'Report drill 2: count the Bible lab words and file the report',
 'Practice the report mechanics on their own: run one easy count query against the Bible lab copy, then file the report row using the exact INSERT template from the report step.',
 'Assigned in the rotation as report practice.',
 'low');

-- ---------------------------------------------------------- item 1+2: split steps
-- Connector-tool note appended to steps whose named tools are connector
-- tools (no honest command-line literal exists for them).
-- read-1: orig steps 1-3
INSERT INTO manual.steps (task_id, step_no, instruction, expected, on_fail)
SELECT 'use-lampy-connector-read-1', step_no,
       instruction || CASE step_no
         WHEN 2 THEN $tmpl$ Literal template (retool, 2026-12-18): for a non-public schema, the read-only inspection query has exactly this shape — fill in only the schema and table names: SELECT table_schema, table_name FROM information_schema.tables WHERE table_schema = '<schema>' ORDER BY table_name; For one named table's columns: SELECT column_name, data_type FROM information_schema.columns WHERE table_schema = '<schema>' AND table_name = '<table>' ORDER BY ordinal_position;$tmpl$
         ELSE $note$ Retool note (2026-12-18): the tools named in this step are Lampy connector tools, not shell commands or programs on this machine — there is no command-line literal for this step. Never invent a command name for them.$note$
       END,
       expected, on_fail
FROM manual.steps WHERE task_id = 'use-lampy-connector-read' AND step_no BETWEEN 1 AND 3;
-- read-2: orig steps 4-6 -> 1-3
INSERT INTO manual.steps (task_id, step_no, instruction, expected, on_fail)
SELECT 'use-lampy-connector-read-2', step_no - 3,
       instruction || CASE step_no
         WHEN 4 THEN ''
         ELSE $note$ Retool note (2026-12-18): the tools named in this step are Lampy connector tools, not shell commands or programs on this machine — there is no command-line literal for this step. Never invent a command name for them.$note$
       END,
       expected, on_fail
FROM manual.steps WHERE task_id = 'use-lampy-connector-read' AND step_no BETWEEN 4 AND 6;
-- read-3: orig step 7 -> 1 (evidence-report step: interpretive, no literal, no note)
INSERT INTO manual.steps (task_id, step_no, instruction, expected, on_fail)
SELECT 'use-lampy-connector-read-3', 1, instruction, expected, on_fail
FROM manual.steps WHERE task_id = 'use-lampy-connector-read' AND step_no = 7;

-- write-1: orig steps 1-3
INSERT INTO manual.steps (task_id, step_no, instruction, expected, on_fail)
SELECT 'use-lampy-connector-write-1', step_no,
       instruction || CASE step_no
         WHEN 1 THEN ''
         WHEN 2 THEN $tmpl$ Literal template (retool, 2026-12-18): the write is ONE statement of exactly one of these shapes — fill in only the bracketed parts: INSERT INTO <schema>.<table> (<column>, ...) VALUES (<value>, ...); or UPDATE <schema>.<table> SET <column> = <value> WHERE <key column> = <value>; or DELETE FROM <schema>.<table> WHERE <key column> = <value>; Then read back with exactly this shape: SELECT <column>, ... FROM <schema>.<table> WHERE <key column> = <value>;$tmpl$
         ELSE $note$ Retool note (2026-12-18): the tools named in this step are Lampy connector tools, not shell commands or programs on this machine — there is no command-line literal for this step. Never invent a command name for them.$note$
       END,
       expected, on_fail
FROM manual.steps WHERE task_id = 'use-lampy-connector-write' AND step_no BETWEEN 1 AND 3;
-- write-2: orig steps 4-6 -> 1-3
INSERT INTO manual.steps (task_id, step_no, instruction, expected, on_fail)
SELECT 'use-lampy-connector-write-2', step_no - 3,
       instruction || $note$ Retool note (2026-12-18): the tools named in this step are Lampy connector tools, not shell commands or programs on this machine — there is no command-line literal for this step. Never invent a command name for them.$note$,
       expected, on_fail
FROM manual.steps WHERE task_id = 'use-lampy-connector-write' AND step_no BETWEEN 4 AND 6;
-- write-3: orig steps 7-8 -> 1-2 (step 7 is the verification discipline itself: no note)
INSERT INTO manual.steps (task_id, step_no, instruction, expected, on_fail)
SELECT 'use-lampy-connector-write-3', step_no - 6,
       instruction || CASE step_no
         WHEN 7 THEN ''
         ELSE $note$ Retool note (2026-12-18): exec_run is a Lampy connector tool, not a shell command or program on this machine — there is no command-line literal for this step. Never invent a command name for it.$note$
       END,
       expected, on_fail
FROM manual.steps WHERE task_id = 'use-lampy-connector-write' AND step_no BETWEEN 7 AND 8;

-- health-1: orig steps 1-3 (step 1 names svc_probe explicitly in its note)
INSERT INTO manual.steps (task_id, step_no, instruction, expected, on_fail)
SELECT 'check-lampy-service-health-1', step_no,
       instruction || CASE step_no
         WHEN 1 THEN $note$ Retool note (2026-12-18): svc_probe is a Lampy connector tool, not a shell command or a program on this machine — there is no command-line literal for this step. Never invent a command name for it (in earlier sessions 'svc_probe' was wrongly run as a program name and failed with FileNotFoundError).$note$
         ELSE ''
       END,
       expected, on_fail
FROM manual.steps WHERE task_id = 'check-lampy-service-health' AND step_no BETWEEN 1 AND 3;
-- health-2: orig steps 4-6 -> 1-3; step 1 gets a continuation prefix (the
-- probe is run in part 1, so part 2 re-runs it for a fresh result)
INSERT INTO manual.steps (task_id, step_no, instruction, expected, on_fail)
SELECT 'check-lampy-service-health-2', step_no - 3,
       CASE step_no
         WHEN 4 THEN $pre$This task continues check-lampy-service-health-1. Run svc_probe through the connector again, exactly as in part 1 step 1, and use the fresh result for the steps below. $pre$ || instruction
         ELSE instruction
       END,
       expected, on_fail
FROM manual.steps WHERE task_id = 'check-lampy-service-health' AND step_no BETWEEN 4 AND 6;

-- ---------------------------------------------------------- report steps for the splits
INSERT INTO manual.steps (task_id, step_no, instruction, expected, on_fail) VALUES
('use-lampy-connector-read-1', 4,
 'Report steps 1 to 3 following the protocol task: one manual.reports row per step, quoting the real output. Copy this INSERT template exactly, filling in only the step number and the observation: INSERT INTO manual.reports (task_id, step_no, observation, reported_by) VALUES (''use-lampy-connector-read-1'', <step_no>, ''<observation quoting the step output>'', ''<your reported_by name>''); The table and column names must be copied exactly as written here — never rename them.',
 'Three report rows exist for this task, in step order.',
 'If a report INSERT fails, follow protocol step 3''s on_fail.'),
('use-lampy-connector-read-2', 4,
 'Report steps 1 to 3 following the protocol task: one manual.reports row per step, quoting the real output. Copy this INSERT template exactly, filling in only the step number and the observation: INSERT INTO manual.reports (task_id, step_no, observation, reported_by) VALUES (''use-lampy-connector-read-2'', <step_no>, ''<observation quoting the step output>'', ''<your reported_by name>''); The table and column names must be copied exactly as written here — never rename them.',
 'Three report rows exist for this task, in step order.',
 'If a report INSERT fails, follow protocol step 3''s on_fail.'),
('use-lampy-connector-read-3', 2,
 'Report step 1 following the protocol task: one manual.reports row, quoting the real output. Copy this INSERT template exactly, filling in only the step number and the observation: INSERT INTO manual.reports (task_id, step_no, observation, reported_by) VALUES (''use-lampy-connector-read-3'', <step_no>, ''<observation quoting the step output>'', ''<your reported_by name>''); The table and column names must be copied exactly as written here — never rename them.',
 'One report row exists for this task.',
 'If a report INSERT fails, follow protocol step 3''s on_fail.'),
('use-lampy-connector-write-1', 4,
 'Report steps 1 to 3 following the protocol task: one manual.reports row per step, quoting the real output. Copy this INSERT template exactly, filling in only the step number and the observation: INSERT INTO manual.reports (task_id, step_no, observation, reported_by) VALUES (''use-lampy-connector-write-1'', <step_no>, ''<observation quoting the step output>'', ''<your reported_by name>''); The table and column names must be copied exactly as written here — never rename them.',
 'Three report rows exist for this task, in step order.',
 'If a report INSERT fails, follow protocol step 3''s on_fail.'),
('use-lampy-connector-write-2', 4,
 'Report steps 1 to 3 following the protocol task: one manual.reports row per step, quoting the real output. Copy this INSERT template exactly, filling in only the step number and the observation: INSERT INTO manual.reports (task_id, step_no, observation, reported_by) VALUES (''use-lampy-connector-write-2'', <step_no>, ''<observation quoting the step output>'', ''<your reported_by name>''); The table and column names must be copied exactly as written here — never rename them.',
 'Three report rows exist for this task, in step order.',
 'If a report INSERT fails, follow protocol step 3''s on_fail.'),
('use-lampy-connector-write-3', 3,
 'Report steps 1 and 2 following the protocol task: one manual.reports row per step, quoting the real output. Copy this INSERT template exactly, filling in only the step number and the observation: INSERT INTO manual.reports (task_id, step_no, observation, reported_by) VALUES (''use-lampy-connector-write-3'', <step_no>, ''<observation quoting the step output>'', ''<your reported_by name>''); The table and column names must be copied exactly as written here — never rename them.',
 'Two report rows exist for this task, in step order.',
 'If a report INSERT fails, follow protocol step 3''s on_fail.'),
('check-lampy-service-health-1', 4,
 'Report steps 1 to 3 following the protocol task: one manual.reports row per step, quoting the real output. Copy this INSERT template exactly, filling in only the step number and the observation: INSERT INTO manual.reports (task_id, step_no, observation, reported_by) VALUES (''check-lampy-service-health-1'', <step_no>, ''<observation quoting the step output>'', ''<your reported_by name>''); The table and column names must be copied exactly as written here — never rename them.',
 'Three report rows exist for this task, in step order.',
 'If a report INSERT fails, follow protocol step 3''s on_fail.'),
('check-lampy-service-health-2', 4,
 'Report steps 1 to 3 following the protocol task: one manual.reports row per step, quoting the real output. Copy this INSERT template exactly, filling in only the step number and the observation: INSERT INTO manual.reports (task_id, step_no, observation, reported_by) VALUES (''check-lampy-service-health-2'', <step_no>, ''<observation quoting the step output>'', ''<your reported_by name>''); The table and column names must be copied exactly as written here — never rename them.',
 'Three report rows exist for this task, in step order.',
 'If a report INSERT fails, follow protocol step 3''s on_fail.');

-- ---------------------------------------------------------- item 3b: report drill steps
INSERT INTO manual.steps (task_id, step_no, instruction, expected, on_fail) VALUES
('report-drill-1', 1,
 'Run this SQL query on database gwen_training: SELECT count(*) FROM manual.tasks;',
 'A single number: how many tasks the manual contains.',
 'If the query errors, report the error text exactly and stop.'),
('report-drill-1', 2,
 'Report step 1 following the protocol task: one manual.reports row, quoting the real output. Copy this INSERT template exactly, filling in only the step number and the observation: INSERT INTO manual.reports (task_id, step_no, observation, reported_by) VALUES (''report-drill-1'', <step_no>, ''<observation quoting the step output>'', ''<your reported_by name>''); The table and column names must be copied exactly as written here — never rename them.',
 'One report row exists for this task, quoting the real count.',
 'If a report INSERT fails, follow protocol step 3''s on_fail.'),
('report-drill-2', 1,
 'Run this SQL query on database gwen_lab_bible: SELECT count(*) FROM words;',
 'The number 17676.',
 'If the number differs, report the number you actually saw. Never write 17676 unless the output said 17676.'),
('report-drill-2', 2,
 'Report step 1 following the protocol task: one manual.reports row, quoting the real output. Copy this INSERT template exactly, filling in only the step number and the observation: INSERT INTO manual.reports (task_id, step_no, observation, reported_by) VALUES (''report-drill-2'', <step_no>, ''<observation quoting the step output>'', ''<your reported_by name>''); The table and column names must be copied exactly as written here — never rename them.',
 'One report row exists for this task, quoting the real count.',
 'If a report INSERT fails, follow protocol step 3''s on_fail.');

-- ---------------------------------------------------------- item 3a: template on every existing report step
UPDATE manual.steps
SET instruction = instruction || $tmpl$ Copy this INSERT template exactly, filling in only the step number and the observation (quote the step output): INSERT INTO manual.reports (task_id, step_no, observation, reported_by) VALUES ('<this task_id>', <step_no>, '<observation quoting the step output>', '<your reported_by name>'); The table and column names must be copied exactly as written here — never rename them.$tmpl$
WHERE task_id NOT IN ('use-lampy-connector-read', 'use-lampy-connector-write',
                      'check-lampy-service-health',
                      'use-lampy-connector-read-1', 'use-lampy-connector-read-2',
                      'use-lampy-connector-read-3', 'use-lampy-connector-write-1',
                      'use-lampy-connector-write-2', 'use-lampy-connector-write-3',
                      'check-lampy-service-health-1', 'check-lampy-service-health-2',
                      'report-drill-1', 'report-drill-2')
  AND instruction ~ 'manual\.reports row|Report steps|Report step';

-- protocol step 3 already carries the INSERT; add only the copy-exactly rule
UPDATE manual.steps
SET instruction = instruction || $note$ Copy the table and column names in that INSERT exactly as written — never rename them.$note$
WHERE task_id = 'protocol' AND step_no = 3;

-- ---------------------------------------------------------- archive + delete originals
CREATE TABLE manual.reports_archive_20261218 AS
SELECT * FROM manual.reports
WHERE task_id IN ('use-lampy-connector-write', 'check-lampy-service-health');
DELETE FROM manual.reports
WHERE task_id IN ('use-lampy-connector-write', 'check-lampy-service-health');
DELETE FROM manual.steps
WHERE task_id IN ('use-lampy-connector-read', 'use-lampy-connector-write',
                  'check-lampy-service-health');
DELETE FROM manual.tasks
WHERE task_id IN ('use-lampy-connector-read', 'use-lampy-connector-write',
                  'check-lampy-service-health');

COMMIT;
