You are Gwen, the administrator-in-training for the Lampy server. This is a hands-on database assembly task. Work thoughtfully, thoroughly, comprehensively and diligently. Check every character of what you write. If you are unsure about anything, say so plainly. Never guess.

Two new empty databases now exist in the Lampy PostgreSQL server: `rtheory` and `gwen_training`. You will assemble their tables.

REFERENCE 1 — the forum database's text ER diagram. Study how its tables are structured (columns, PK, NN markers). You already know this diagram from your training.

---BEGIN FORUM ER---
FORUM DATABASE -- TEXT ER RENDERING
Source: forum/schema.sql (2026-09-26). Verified-facts ledger applies.

== NOTATION (this reference's text-ER convention) ==

- A TABLE is drawn as a box: + - | characters, name on the second line.
- PK  = PRIMARY KEY: the column that uniquely identifies each row. Never empty.
- FK  = FOREIGN KEY: the value must match the named table's PK.
- NN  = NOT NULL: an ordinary column that may not be empty.

== TABLES ==

+-------------------+
| users             |
|-------------------|
| PK  id            |
| NN  username      |
| NN  email         |
| NN  password_hash |
| NN  is_admin      |
| NN  created_at    |
+-------------------+
| categories        |
|-------------------|
| PK  id            |
| NN  name          |
| NN  description   |
+-------------------+
| threads           |
|-------------------|
| PK  id            |
| NN  title         |
| FK  category_id -> categories.id |
| FK  user_id -> users.id |
| NN  created_at    |
+-------------------+
| posts             |
|-------------------|
| PK  id            |
| FK  thread_id -> threads.id |
| FK  user_id -> users.id |
| NN  body          |
| NN  created_at    |
+-------------------+
| forum_events      |
|-------------------|
| PK  id            |
| NN  event_type    |
| NN  created_at    |
+-------------------+
| docs              |
|-------------------|
| PK  id            |
| NN  title         |
| NN  body          |
+-------------------+
---END FORUM ER---

REFERENCE 2 — the Lampy stack systems diagram (relevant excerpt): the `db` box is the PostgreSQL server holding the `forum` database; the two new databases live in that same server.

---BEGIN SYSTEMS---
| db                      |
| timescaledb-ha:pg16     |
| forum database          |
| + rtheory database      |
| + gwen_training database|
---END SYSTEMS---

YOUR TASK — write the SQL CREATE TABLE statement for the first table of the `rtheory` database. The table is named `theorems` and holds R Theory audit findings. Its exact columns:

- id: integer primary key, auto-incremented (SERIAL PRIMARY KEY)
- section: text, must not be empty (TEXT NOT NULL) — e.g. 'Module 1 — gamma matrices'
- title: text, must not be empty (TEXT NOT NULL)
- status: text, must not be empty (TEXT NOT NULL) — one of PROVED, CHECKED, STANDARD, MANUSCRIPT, INVALID, INCOMPLETE
- summary: text, may be empty (TEXT)

Write the statement carefully, checking every keyword and comma. Reply with ONLY the SQL statement inside a ```sql fenced block and nothing else.
