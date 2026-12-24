"""Extract the FLAT v1 Bible shape (Genesis slice) from the local SQLite
bible.db into a SQL file for the gwen_lab_bible lab database.
Faithful denormalization: no PKs, no FKs, repeated (book,chapter,verse),
inline strongs/morph TEXT, lexicon blob columns intact."""
import sqlite3

SRC = "/home/hatch/workspace/bible-project/bible.db"
OUT = "/home/hatch/workspace/gwen/finetune/bible_slice.sql"
BOOK = 1  # Genesis

db = sqlite3.connect(f"file:{SRC}?mode=ro", uri=True)

def lit(v):
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"

def emit(f, table, where=""):
    cols = [(r[1], r[2] or "TEXT") for r in db.execute(f"PRAGMA table_info({table})")]
    names = ", ".join(c[0] for c in cols)
    defs = ", ".join(f"{c[0]} {c[1]}" for c in cols)
    f.write(f"DROP TABLE IF EXISTS {table};\nCREATE TABLE {table} ({defs});\n")
    rows = db.execute(f"SELECT {names} FROM {table} {where}").fetchall()
    B = 400
    for i in range(0, len(rows), B):
        batch = rows[i:i + B]
        vals = ",\n".join("(" + ", ".join(lit(v) for v in r) + ")" for r in batch)
        f.write(f"INSERT INTO {table} ({names}) VALUES\n{vals};\n")
    print(table, len(rows), "rows")
    return len(rows)

with open(OUT, "w", encoding="utf-8") as f:
    f.write("-- gwen_lab_bible: FLAT v1 slice, Genesis (book=1), from bible.db v1.\n")
    f.write("-- Deliberately denormalized: this is the normalization-exercise target.\n")
    emit(f, "books")
    emit(f, "words", f"WHERE book={BOOK}")
    emit(f, "kjv_words", f"WHERE book={BOOK}")
    emit(f, "ylt_verses", f"WHERE book={BOOK}")
    emit(f, "lexicon",
         f"WHERE root_id IN (SELECT DISTINCT root_id FROM words WHERE book={BOOK})"
         " ORDER BY root_id, root_form_seq, vowel_seq LIMIT 3000")
print("wrote", OUT)
