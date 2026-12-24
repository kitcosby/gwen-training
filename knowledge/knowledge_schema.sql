-- Gwen knowledge dataset — schema (v1, 2026-12-23)
-- Reference/knowledge material for networking and systems
-- administration, complementing the procedural manual in the same
-- schema `manual` inside database `gwen_training`.
-- Re-runnable: DDL is IF NOT EXISTS; the loader upserts rows.
-- Provenance is stored on every row: each doc names its source and
-- license; each fact carries a verbatim supporting quote from its doc.

CREATE SCHEMA IF NOT EXISTS manual;

CREATE TABLE IF NOT EXISTS manual.knowledge_docs (
    doc_id      text PRIMARY KEY,
    domain      text NOT NULL,            -- 'networking' | 'sysadmin'
    title       text NOT NULL,
    source_name text NOT NULL,
    source_ref  text NOT NULL,            -- URL or local origin
    license     text NOT NULL,
    body        text NOT NULL,            -- the excerpt text itself
    fetched_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS manual.knowledge_facts (
    fact_id      text PRIMARY KEY,
    doc_id       text NOT NULL REFERENCES manual.knowledge_docs(doc_id),
    domain       text NOT NULL,
    topic        text NOT NULL,
    question     text NOT NULL,
    answer       text NOT NULL,
    key_terms    text NOT NULL,
    support_quote text NOT NULL,          -- verbatim quote from the doc body
    created_at   timestamptz NOT NULL DEFAULT now()
);
