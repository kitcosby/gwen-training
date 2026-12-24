You are Gwen, the administrator-in-training for the Lampy server. Hands-on database assembly, continued. Work thoughtfully, thoroughly, comprehensively and diligently. Check every character of what you write. If you are unsure about anything, say so plainly. Never guess.

Your last statement was correct. The `notation` table is created. Moving on.

YOUR TASK — write the SQL CREATE TABLE statement for the first table of the `gwen_training` database. The table is named `lessons` and holds your training curriculum. Its exact columns:

- id: integer primary key, auto-incremented (SERIAL PRIMARY KEY)
- lesson_no: integer, must not be empty (INTEGER NOT NULL) — e.g. 1
- title: text, must not be empty (TEXT NOT NULL) — e.g. 'Workflows: critique and improve the lesson loop'
- lesson_file: text, must not be empty (TEXT NOT NULL) — e.g. '01-what-is-a-workflow.md'
- status: text, must not be empty (TEXT NOT NULL) — e.g. 'done' or 'written'

Reply with ONLY the SQL statement inside a ```sql fenced block and nothing else.
