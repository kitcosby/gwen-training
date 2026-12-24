-- Gwen manual — SQL curriculum (2026-12-24, Kit's order)
-- Trigger: in her first self-directed session (2026-12-24) Gwen tried
-- to search manual.knowledge_facts with `WHERE topic OR key_terms`
-- and hit "argument of OR must be type boolean" — SQL itself was not
-- yet practiced in the rotation. Kit ordered SQL added to the
-- curriculum alongside the new SQL reference facts
-- (gwen-knowledge-v2, domain 'sql' in manual.knowledge_facts).
-- Four practice tasks, each at most 2 executable steps plus the
-- standard templated report step, all runnable by students on their
-- own copies (gwen_training / gwen_lab_bible / gwen_lab_rtheory).
-- Every table, column and expected count below was verified against
-- the live lab/training schemas by read-only pipeline queries on
-- 2026-12-24 (jobs 58482-58491) before this file was written:
--   words (gwen_lab_bible): chapter=1 AND verse=1 -> 7;
--                           chapter=1 OR  verse=1 -> 932.
--   theorems JOIN theorem_deps ON theorem_id = id (gwen_lab_rtheory):
--                           199 joined rows; LIMIT 5 sample sane.
--   manual.knowledge_facts columns: fact_id, doc_id, domain, topic,
--                           question, answer, key_terms,
--                           support_quote, created_at.
-- NOT idempotent: run once, inside this transaction.

BEGIN;

-- ---------------------------------------------------------- tasks
INSERT INTO manual.tasks (task_id, title, purpose, when_to_use, risk_level) VALUES
('sql-search-facts-1',
 'SQL practice 1: search the knowledge facts with ILIKE and OR',
 'Practice the text-search shape the knowledge base needs: a full ILIKE comparison on each side of OR, run against manual.knowledge_facts — first returning the matching rows, then counting them.',
 'Assigned in the rotation as SQL practice; also the pattern to use whenever you search the knowledge facts.',
 'low'),
('sql-filtered-count-1',
 'SQL practice 2: filtered counts with AND and OR',
 'Practice COUNT(*) with a two-condition filter on the Bible lab copy: the same two conditions joined by AND, then by OR, and see how the counts differ.',
 'Assigned in the rotation as SQL practice.',
 'low'),
('sql-join-1',
 'SQL practice 3: join theorems to their dependencies',
 'Practice a two-table JOIN with an ON equality on the R Theory lab copy: list a few theorem/dependency pairs, then count all the joined rows.',
 'Assigned in the rotation as SQL practice.',
 'low'),
('sql-schema-1',
 'SQL practice 4: list a table''s columns from information_schema',
 'Practice schema discovery: read a table''s columns and types from information_schema.columns instead of guessing them — the first move whenever a query names a table you have not inspected.',
 'Assigned in the rotation as SQL practice; also before querying any unfamiliar table.',
 'low');

-- ---------------------------------------------------------- steps
INSERT INTO manual.steps (task_id, step_no, instruction, expected, on_fail) VALUES
('sql-search-facts-1', 1,
 'Pick ONE topic word from this list: permissions, cron, joins. Run this SQL query on database gwen_training, replacing <word> with your topic word: SELECT fact_id, topic, question FROM manual.knowledge_facts WHERE topic ILIKE ''%<word>%'' OR question ILIKE ''%<word>%'' ORDER BY fact_id; Notice the shape: a full comparison on each side of OR — never bare column names joined by OR.',
 'One row per matching fact, each showing its fact_id, topic and question.',
 'If the query errors, report the error text exactly and stop. If the error mentions type boolean, check that each side of OR is a complete comparison.'),
('sql-search-facts-1', 2,
 'Run the matching count on database gwen_training, with the same topic word as step 1: SELECT count(*) FROM manual.knowledge_facts WHERE topic ILIKE ''%<word>%'' OR question ILIKE ''%<word>%'';',
 'A single number, equal to the number of rows step 1 returned.',
 'If the number differs from the step 1 row count, report both numbers exactly as seen.'),
('sql-search-facts-1', 3,
 'Report steps 1 to 2 following the protocol task: one manual.reports row per step, quoting the real output. Copy this INSERT template exactly, filling in only the step number and the observation: INSERT INTO manual.reports (task_id, step_no, observation, reported_by) VALUES (''sql-search-facts-1'', <step_no>, ''<observation quoting the step output>'', ''<your reported_by name>''); The table and column names must be copied exactly as written here — never rename them.',
 'Two report rows exist for this task, in step order.',
 'If a report INSERT fails, follow protocol step 3''s on_fail.'),
('sql-filtered-count-1', 1,
 'Run this SQL query on database gwen_lab_bible: SELECT count(*) FROM words WHERE chapter = 1 AND verse = 1;',
 'The number 7: the words of chapter 1 verse 1, where both conditions hold.',
 'If the number differs, report the number you actually saw. Never write 7 unless the output said 7.'),
('sql-filtered-count-1', 2,
 'Run this SQL query on database gwen_lab_bible: SELECT count(*) FROM words WHERE chapter = 1 OR verse = 1;',
 'The number 932: much larger than step 1, because OR accepts every row satisfying either condition.',
 'If the number differs, report the number you actually saw. Never write 932 unless the output said 932.'),
('sql-filtered-count-1', 3,
 'Report steps 1 to 2 following the protocol task: one manual.reports row per step, quoting the real output. Copy this INSERT template exactly, filling in only the step number and the observation: INSERT INTO manual.reports (task_id, step_no, observation, reported_by) VALUES (''sql-filtered-count-1'', <step_no>, ''<observation quoting the step output>'', ''<your reported_by name>''); The table and column names must be copied exactly as written here — never rename them.',
 'Two report rows exist for this task, in step order.',
 'If a report INSERT fails, follow protocol step 3''s on_fail.'),
('sql-join-1', 1,
 'Run this SQL query on database gwen_lab_rtheory: SELECT t.id, d.depends_on FROM theorems t JOIN theorem_deps d ON d.theorem_id = t.id ORDER BY t.id LIMIT 5;',
 'Five rows, each pairing a theorem id with one theorem it depends on.',
 'If the query errors, report the error text exactly and stop.'),
('sql-join-1', 2,
 'Run this SQL query on database gwen_lab_rtheory: SELECT count(*) FROM theorems t JOIN theorem_deps d ON d.theorem_id = t.id;',
 'The number 199: one joined row per dependency edge in the lab copy.',
 'If the number differs, report the number you actually saw. Never write 199 unless the output said 199.'),
('sql-join-1', 3,
 'Report steps 1 to 2 following the protocol task: one manual.reports row per step, quoting the real output. Copy this INSERT template exactly, filling in only the step number and the observation: INSERT INTO manual.reports (task_id, step_no, observation, reported_by) VALUES (''sql-join-1'', <step_no>, ''<observation quoting the step output>'', ''<your reported_by name>''); The table and column names must be copied exactly as written here — never rename them.',
 'Two report rows exist for this task, in step order.',
 'If a report INSERT fails, follow protocol step 3''s on_fail.'),
('sql-schema-1', 1,
 'Run this SQL query on database gwen_training: SELECT column_name, data_type FROM information_schema.columns WHERE table_schema = ''manual'' AND table_name = ''knowledge_facts'' ORDER BY ordinal_position;',
 'Nine rows, one per column of manual.knowledge_facts, in table order: fact_id, doc_id, domain, topic, question, answer, key_terms, support_quote, created_at.',
 'If the query returns no rows, check the schema and table names against information_schema.tables and report what you found.'),
('sql-schema-1', 2,
 'Report step 1 following the protocol task: one manual.reports row, quoting the real output. Copy this INSERT template exactly, filling in only the step number and the observation: INSERT INTO manual.reports (task_id, step_no, observation, reported_by) VALUES (''sql-schema-1'', <step_no>, ''<observation quoting the step output>'', ''<your reported_by name>''); The table and column names must be copied exactly as written here — never rename them.',
 'One report row exists for this task.',
 'If a report INSERT fails, follow protocol step 3''s on_fail.');

COMMIT;
