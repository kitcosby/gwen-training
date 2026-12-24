# Gwen knowledge dataset v1 — build record (2026-12-23)

> **Repository note (2026-12-24).** This document is the dated build
> record: the v1 sections below describe the dataset as built
> (172 facts), and the v2 section at the end records the SQL-domain
> addition. Current totals: **48 source documents, 220 facts
> (94 networking / 78 sysadmin / 48 sql)**, all loaded in
> `manual.knowledge_docs` / `manual.knowledge_facts`. The raw HTML
> downloads under `sources/raw/` are not carried in the git
> repository; rebuild the excerpts with `build_sources.py` /
> `build_sources_sql.py`.

Kit's goal: "build a training data set with reference material for
administering the computer" — reference/knowledge material for
networking and systems administration, complementing the procedural
manual (`manual.tasks`/`steps`) and the tool-use fine-tune corpus
(`gwen-sft-v1`, 382 verified examples). This v1 adds the knowledge
layer: sourced excerpts in the manual DB plus atomic, provenance-
carrying facts, and an SFT export generated from those facts.

## Contents (all counts counted from the files at build time)

- **36 source documents** (16 networking, 20 sysadmin) in `sources/`
  as plain-text excerpts, each with an attribution header (source,
  reference, license). Raw downloads are kept in `sources/raw/` so
  `build_sources.py` can rebuild the excerpts deterministically.
- **172 atomic facts** in `facts.jsonl` (94 networking, 78 sysadmin),
  each with question, answer, key_terms, and a **verbatim supporting
  quote** from exactly one source excerpt. `verify_facts.py` checks
  every quote against its excerpt (whitespace-normalized): **172/172
  pass**. A random 10-fact spot-check against the excerpts also
  passed 10/10.
- **516 SFT examples** in `exports/gwen-knowledge-v1/`
  (`train.jsonl` 472, `eval.jsonl` 44, `manifest.json`), in the
  gwen-sft-v1 `{"messages": [...]}` format, three formats per fact
  (172 each): direct Q&A, scenario-framed Q&A (the framing adds no
  factual content), and define-the-term. Split and dedup use the
  corpus rule: content_hash = sha256 of
  `json.dumps(messages, sort_keys=True)`; eval when
  `int(hash[:8], 16) % 10 == 0`. **These examples are NOT loaded into
  the examples DB** — that decision follows review.

## Sources and licenses (only license-cleared sources were used)

| Source | License | Used for |
|---|---|---|
| Debian Administrator's Handbook (debian.org) | CC BY-SA 3.0 / GPL dual | DHCP, DNS, IPv6, routing, SSH login, unix services/systemd, syslog, monitoring, users/groups, accounts, cron, network services (12 sections) |
| IETF RFCs 791, 793, 1034, 1918, 2131, 8200, 9110 (rfc-editor.org) | Reproduced with attribution | IPv4 header, TCP, DNS concepts, private addressing, DHCP, IPv6 header, HTTP methods/status codes |
| PostgreSQL documentation (postgresql.org) | PostgreSQL License (permissive) | pg_dump backup/restore, server configuration |
| Apache HTTP Server documentation 2.4 (httpd.apache.org) | Apache License 2.0 | Name-based virtual hosts, configuration sections |
| Linux man pages extracted from this VM's /usr/share/man | Local system copies | ss, ip, ssh, systemctl, journalctl, chmod, df, du, ps, top, mount, useradd |

**Exclusions honored:** Beej's Guide text (CC BY-NC-ND — no
derivatives), Arch Wiki (GFDL), and all copyrighted textbooks were
not used. The local system has no crontab man page, so cron facts
come from the Handbook's cron chapter instead. No fact was written
from model knowledge: every fact's answer is supported by its stored
quote, and facts whose quote failed verification were fixed to the
excerpt's actual wording or dropped during the build.

## Schema (knowledge_schema.sql, idempotent)

- `manual.knowledge_docs` — doc_id PK, domain, title, source_name,
  source_ref, license, body (the excerpt), fetched_at.
- `manual.knowledge_facts` — fact_id PK, doc_id FK, domain, topic,
  question, answer, key_terms, support_quote (the verbatim quote).

## DB load status: LOADED (verified 2026-12-24)

`load_knowledge.py` applies the schema and upserts all docs and
facts through the standard pipeline client (jobs staged
`requested_by='claude'`, db `gwen_training`, writable). The first
load attempt on 2026-12-23 failed at the transport leg —
`[ssh] Connection closed by UNKNOWN port 65535 (after 3 attempts)`,
the tunnel-proxy refusal pattern seen all afternoon — before any job
was staged. The load subsequently completed (pipeline job 58372),
and on 2026-12-24 ~01:05 PT a read-only pipeline query re-verified
the DB-side counts directly from `gwen_training`:
`manual.knowledge_docs` = 36, `manual.knowledge_facts` = 172
(94 networking / 78 sysadmin) — exactly matching the files
(172/172 quotes pass `verify_facts.py`; exports 472 train + 44 eval
= 516). The loader remains idempotent if a re-run is ever needed:

```
python3 ~/workspace/gwen/knowledge/load_knowledge.py
```

Still pending, and distinct from this load: the 516 SFT examples in
`exports/gwen-knowledge-v1/` are NOT loaded into the examples DB —
that step waits on Kit's review (see the manifest note).

## v2 — SQL domain (2026-12-24, Kit's order)

Trigger: in her first self-directed session Gwen tried to search
`manual.knowledge_facts` with `WHERE topic OR key_terms` and hit
"argument of OR must be type boolean" — SQL itself was missing from
the referenceable knowledge. Kit ordered an SQL manual added to the
database and SQL tasks added to the curriculum (the curriculum half
is `~/workspace/gwen/manual/sql_curriculum_2026-12-24.sql`).

- **12 new source documents** (`doc-pgsql-*.txt` in `sources/`,
  raw HTML in `sources/raw/pg-*.html`), all from the PostgreSQL
  documentation (PostgreSQL License): the tutorial's querying /
  joins / aggregates pages, table expressions (FROM, WHERE,
  GROUP BY), ORDER BY + LIMIT, logical + comparison operators,
  LIKE pattern matching, lexical structure (identifiers, string
  constants, operator precedence), the INSERT reference, the
  information_schema columns view, the boolean type, and the
  error-codes appendix (class 42). Built by `build_sources_sql.py`
  and appended to `docs_index.json` — the DB now holds **48 docs**.
- **48 new facts** (`facts_data_sql.py`, ids `sql-001`…`sql-048`),
  domain `sql`, in the exact v1 format with verbatim supporting
  quotes. `facts_data.py` folds them into `FACTS`, so
  `verify_facts.py` covers the full set: **220 facts, 0 failures**.
  Coverage targets the students' failure modes: WHERE as a Boolean
  expression, OR joining comparisons (never bare columns — with
  the `topic ILIKE '%x%' OR question ILIKE '%x%'` worked shape),
  comparison operators, single-quote string literals, LIKE/ILIKE
  and % wildcards, AND binding tighter than OR, aggregates with
  WHERE and GROUP BY, JOIN … ON equality, ORDER BY/LIMIT, the
  INSERT … VALUES shape (applied to manual.reports),
  information_schema.columns discovery, NULL handling, and what
  psql errors 42P01 / 42703 / 42804 / 42601 mean.
- **DB load: LOADED and re-verified 2026-12-24.** `load_knowledge.py`
  (counts query extended with the sql domain) upserted all 48 docs
  and 220 facts; an independent read-back from `gwen_training`
  confirmed: docs 48, facts 220 — networking 94, sysadmin 78,
  **sql 48**.
- **Export**: `build_dataset_v2.py` wrote
  `exports/gwen-knowledge-v2/` covering the FULL fact set (220
  facts → 660 examples: train 589, eval 71; by domain —
  networking 282, sysadmin 234, sql 144). As with v1, these SFT
  examples are **NOT loaded into the examples DB** — that step
  waits on Kit's review.

## How the drivers could quiz from this later (not built)

The manual and study drivers could draw a fourth drill family from
`manual.knowledge_facts`: pick a fact, ask its question (or a
define-the-term variant), and grade the student's answer against the
fact's `key_terms` and `answer` with the same fabrication discipline
used elsewhere — a stated value that appears in neither the answer
nor the supporting quote fails the exchange. Because every fact
carries its quote, a "show your source" follow-up is also gradeable.
No driver was modified in this build.

## Files

- `build_sources.py` — fetch-excerpt builder (raw → `sources/doc-*.txt` + `docs_index.json`)
- `build_sources_sql.py` — v2 excerpt builder for the PostgreSQL SQL pages (appends to `docs_index.json`)
- `facts_data.py` — the authored facts (source of `facts.jsonl`)
- `facts_data_sql.py` — the v2 SQL-domain facts (folded into `facts_data.FACTS`)
- `build_dataset_v2.py` — v2 export builder (`exports/gwen-knowledge-v2/`)
- `verify_facts.py` — mechanical quote-vs-excerpt verification
- `build_dataset.py` — writes `facts.jsonl` and the SFT export + manifest
- `knowledge_schema.sql`, `load_knowledge.py` — DB schema and loader
- `sources/` — excerpt files; `sources/raw/` — original downloads
