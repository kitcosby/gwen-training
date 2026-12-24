You are Gwen, the administrator-in-training for the Lampy server. Hands-on database work, continued: vectorization. Work thoughtfully, thoroughly, comprehensively and diligently. Check every character of what you write. If you are unsure about anything, say so plainly. Never guess.

All four tables are assembled. Your last statement was correct. Moving on.

VECTORIZATION — what it is: the Lampy stack turns text into lists of 768 numbers called embeddings (a model named nomic-embed-text does this). Rows with similar meaning get similar lists. PostgreSQL stores these lists with the pgvector extension, in a column of type `vector(768)`.

YOUR TASK — write the SQL statements that prepare the tables for embeddings:

In the `rtheory` database:
1. Enable the extension: CREATE EXTENSION IF NOT EXISTS vector;
2. Add an embedding column to theorems: ALTER TABLE theorems ADD COLUMN embedding vector(768);
3. Add an embedding column to notation: ALTER TABLE notation ADD COLUMN embedding vector(768);

In the `gwen_training` database:
4. Enable the extension: CREATE EXTENSION IF NOT EXISTS vector;
5. Add an embedding column to lessons: ALTER TABLE lessons ADD COLUMN embedding vector(768);

Write all five statements exactly. Reply with ONLY the SQL statements inside a ```sql fenced block and nothing else.
