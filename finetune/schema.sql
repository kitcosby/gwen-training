-- gwen_training schema v1 (design: finetune/DATASET_DB.md)
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS datasets (
  id          serial PRIMARY KEY,
  name        text UNIQUE NOT NULL,
  created_at  timestamptz NOT NULL DEFAULT now(),
  generator   text,
  notes       text
);

CREATE TABLE IF NOT EXISTS examples (
  id           bigserial PRIMARY KEY,
  dataset_id   int NOT NULL REFERENCES datasets(id),
  category     text NOT NULL,
  messages     jsonb NOT NULL,
  text         text NOT NULL,
  token_count  int,
  source       jsonb,
  verified     boolean NOT NULL DEFAULT false,
  evidence     jsonb,
  split        text NOT NULL CHECK (split IN ('train','eval')),
  content_hash text NOT NULL,
  created_at   timestamptz NOT NULL DEFAULT now(),
  UNIQUE (dataset_id, content_hash)
);
CREATE INDEX IF NOT EXISTS examples_by_cat
  ON examples (dataset_id, category, split);

CREATE TABLE IF NOT EXISTS failure_census (
  id           serial PRIMARY KEY,
  dataset_id   int NOT NULL REFERENCES datasets(id),
  failure_mode text NOT NULL,
  attempts     int NOT NULL,
  note         text
);
