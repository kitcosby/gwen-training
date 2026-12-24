#!/usr/bin/env python3
"""build_sources_sql.py — v2 extension (2026-12-24): extract plain-text
excerpts from the fetched PostgreSQL SQL-language documentation pages
(sources/raw/pg-*.html) into knowledge/sources/doc-pgsql-*.txt, each
with the same attribution-header convention as v1, and APPEND the new
docs to docs_index.json (v1 entries preserved untouched).

Kit's order 2026-12-24: Gwen's first self-directed session failed on
`WHERE topic OR key_terms` ("argument of OR must be type boolean") —
SQL itself was missing from the referenceable knowledge. This adds the
SQL language as a third domain ('sql') alongside networking/sysadmin.

The html/slice helpers are copied from build_sources.py rather than
imported, because importing that module re-runs the whole v1 build.
Idempotent: re-running rewrites the same excerpt files and does not
duplicate docs_index entries.
"""
import json, re
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "sources"
RAW = SRC / "raw"

# ---------------------------------------------------------------- html
class TextStrip(HTMLParser):
    BLOCK = {"p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "pre",
             "dt", "dd", "blockquote", "section", "article"}
    SKIP = {"script", "style", "nav", "header", "footer"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_text(path):
    p = TextStrip()
    p.feed(path.read_text(encoding="utf-8", errors="replace"))
    txt = "".join(p.out)
    txt = re.sub(r"[ \t]+", " ", txt)
    txt = re.sub(r"\n\s*\n\s*\n+", "\n\n", txt)
    return txt.strip() + "\n"


def slice_between(text, start_pat, end_pat, max_chars=30000, end_occurrence=1):
    lines = text.splitlines()
    si = next((i for i, l in enumerate(lines) if re.search(start_pat, l)), None)
    if si is None:
        raise ValueError(f"start anchor not found: {start_pat}")
    ei, seen = len(lines), 0
    for i in range(si + 5, len(lines)):
        if re.search(end_pat, lines[i]):
            seen += 1
            if seen >= end_occurrence:
                ei = i
                break
    out = "\n".join(lines[si:ei]).strip() + "\n"
    return out[:max_chars]


PG = "PostgreSQL Documentation"
PG_LIC = "PostgreSQL License"
BASE = "https://www.postgresql.org/docs/current/"
END = r"Submit correction"

DOCS = []  # (doc_id, domain, title, source_name, source_ref, license, file)

def reg(doc_id, title, source_ref, fname, body):
    header = (f"Source: {PG} — {title}\n"
              f"Reference: {source_ref}\nLicense: {PG_LIC}\n"
              f"Excerpt extracted 2026-12-24 for the Gwen/Dee/Quinn Lampy "
              f"training dataset.")
    (SRC / fname).write_text(header + "\n\n" + body, encoding="utf-8")
    print(f"{fname}: {len(body)} chars")
    DOCS.append((doc_id, "sql", title, PG, source_ref, PG_LIC, fname))


def page(name):
    return html_text(RAW / f"pg-{name}.html")


# ---------------------------------------------------------------- docs
reg("pgsql-select-basics",
    "SQL tutorial: querying a table (SELECT, WHERE, ORDER BY, DISTINCT)",
    BASE + "tutorial-select.html", "doc-pgsql-select-basics.txt",
    slice_between(page("tutorial-select"),
                  r"2\.5\.\s+Querying a Table #", END))

reg("pgsql-joins",
    "SQL tutorial: joins between tables",
    BASE + "tutorial-join.html", "doc-pgsql-joins.txt",
    slice_between(page("tutorial-join"),
                  r"2\.6\.\s+Joins Between Tables #", END))

reg("pgsql-aggregates",
    "SQL tutorial: aggregate functions and GROUP BY",
    BASE + "tutorial-agg.html", "doc-pgsql-aggregates.txt",
    slice_between(page("tutorial-agg"),
                  r"2\.7\.\s+Aggregate Functions #", END))

reg("pgsql-table-expressions",
    "Queries: table expressions (FROM, WHERE, GROUP BY, join conditions)",
    BASE + "queries-table-expressions.html", "doc-pgsql-table-expressions.txt",
    slice_between(page("queries-table-expressions"),
                  r"7\.2\.\s+Table Expressions #", END, 34000))

reg("pgsql-order-limit",
    "Queries: sorting rows (ORDER BY) and LIMIT/OFFSET",
    BASE + "queries-order.html and " + BASE + "queries-limit.html",
    "doc-pgsql-order-limit.txt",
    slice_between(page("queries-order"),
                  r"7\.5\.\s+Sorting Rows \(ORDER BY\) #", END)
    + "\n"
    + slice_between(page("queries-limit"),
                    r"7\.6\.\s+LIMIT and OFFSET #", END))

reg("pgsql-operators",
    "Functions and operators: logical operators and comparison operators",
    BASE + "functions-logical.html and " + BASE + "functions-comparison.html",
    "doc-pgsql-operators.txt",
    slice_between(page("functions-logical"),
                  r"9\.1\.\s+Logical Operators #", END)
    + "\n"
    + slice_between(page("functions-comparison"),
                    r"9\.2\.\s+Comparison Functions and Operators #", END, 16000))

reg("pgsql-matching",
    "Functions and operators: pattern matching with LIKE and ILIKE",
    BASE + "functions-matching.html", "doc-pgsql-matching.txt",
    slice_between(page("functions-matching"),
                  r"9\.7\.1\.\s+LIKE #", r"9\.7\.2\.\s+SIMILAR TO"))

lex = page("sql-syntax-lexical")
reg("pgsql-literals",
    "SQL syntax: identifiers, string constants, and operator precedence",
    BASE + "sql-syntax-lexical.html", "doc-pgsql-literals.txt",
    slice_between(lex, r"4\.1\.1\.\s+Identifiers and Key Words #",
                  r"4\.1\.2\.\s+Constants #")
    + "\n"
    + slice_between(lex, r"4\.1\.2\.1\.\s+String Constants #",
                    r"4\.1\.2\.2\.")
    + "\n"
    + slice_between(lex, r"4\.1\.6\.\s+Operator Precedence #", END))

reg("pgsql-insert",
    "SQL command reference: INSERT",
    BASE + "sql-insert.html", "doc-pgsql-insert.txt",
    slice_between(page("sql-insert"),
                  r"INSERT — create new rows in a table", END, 11000))

reg("pgsql-infoschema-columns",
    "The information schema: the columns view",
    BASE + "infoschema-columns.html", "doc-pgsql-infoschema-columns.txt",
    slice_between(page("infoschema-columns"),
                  r"35\.17\.\s+columns #", END, 12000))

reg("pgsql-errcodes",
    "Appendix: PostgreSQL error codes, class 42 (syntax error or access rule violation)",
    BASE + "errcodes-appendix.html", "doc-pgsql-errcodes.txt",
    slice_between(page("errcodes-appendix"),
                  r"Class 42 — Syntax Error or Access Rule Violation",
                  r"Class 43", 9000))

reg("pgsql-boolean",
    "Data types: the boolean type",
    BASE + "datatype-boolean.html", "doc-pgsql-boolean.txt",
    slice_between(page("datatype-boolean"),
                  r"8\.6\.\s+Boolean Type #", END))

# ------------------------------------------------------- docs_index.json
idx_path = HERE / "docs_index.json"
idx = json.loads(idx_path.read_text())
have = {d["doc_id"] for d in idx}
for doc_id, domain, title, source_name, source_ref, license_, fname in DOCS:
    if doc_id in have:
        continue
    idx.append({"doc_id": doc_id, "domain": domain, "title": title,
                "source_name": source_name, "source_ref": source_ref,
                "license": license_, "file": fname})
idx_path.write_text(json.dumps(idx, indent=1))
print(f"docs_index: {len(idx)} docs ({len(DOCS)} sql added this run)")
