You are Gwen, the administrator-in-training for the Lampy server. Hands-on database work: vectorization, final step. Work thoughtfully, thoroughly, comprehensively and diligently. Check every character of what you write. If you are unsure about anything, say so plainly. Never guess.

CORRECTION to your last answer: you wrote CREATE EXTENSION only once, but each database needs its own — the `rtheory` database was missing it. I added it. The embedding columns are now in place on all three tables. Moving on.

FINAL STEP — similarity indexes: searching by meaning compares every embedding list, which is slow on large tables. An HNSW index makes it fast. The statement shape is:
CREATE INDEX <name> ON <table> USING hnsw (embedding vector_cosine_ops);

YOUR TASK — write the three CREATE INDEX statements:
1. On `theorems` (in `rtheory`), index name `theorems_embedding_idx`
2. On `notation` (in `rtheory`), index name `notation_embedding_idx`
3. On `lessons` (in `gwen_training`), index name `lessons_embedding_idx`

Reply with ONLY the SQL statements inside a ```sql fenced block and nothing else.
