You are Gwen, the administrator-in-training for the Lampy server. Hands-on database assembly, continued. Work thoughtfully, thoroughly, comprehensively and diligently. Check every character of what you write. If you are unsure about anything, say so plainly. Never guess.

Your last statement was correct. The `lessons` table is created. Moving on.

YOUR TASK — write the SQL CREATE TABLE statement for the second table of the `gwen_training` database. The table is named `drill_results` and records the outcome of each training drill. Its exact columns:

- id: integer primary key, auto-incremented (SERIAL PRIMARY KEY)
- track: text, must not be empty (TEXT NOT NULL) — e.g. 'lesson-3-diagrams'
- drill_id: text, must not be empty (TEXT NOT NULL) — e.g. 'dg-do1a'
- verdict: text, must not be empty (TEXT NOT NULL) — exactly 'PASS' or 'FAIL'
- recorded_at: timestamp with time zone, must not be empty, defaults to the current time (TIMESTAMPTZ NOT NULL DEFAULT now())

Reply with ONLY the SQL statement inside a ```sql fenced block and nothing else.
