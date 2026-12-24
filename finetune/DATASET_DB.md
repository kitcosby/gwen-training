# Training dataset in the Lampy database — design

Kit, 2026-11-02: "Ideally, I would like to load the Lampy database with
training set data well encoded — you know, industrial training."

Reading: the fine-tune corpus lives in the Lampy PostgreSQL as a
first-class, well-encoded dataset — industry-standard SFT encoding,
versioned, queryable, exportable — not as loose files.

## Storage

- New dedicated database `gwen_training` on the Lampy PostgreSQL
  (psql at /usr/local/pgsql/bin/psql, user postgres). Additive only:
  the rtheory / bible / forum databases are never touched.
- Tables:
  - `datasets` — version registry: id, name, created_at, generator
    version, notes, counts per category, export manifest.
  - `examples` — one row per training example:
    - `id` bigserial, `dataset_id` FK
    - `category` (python_program | shell_script | ssh_drill |
      verbatim_capture | evidence_report | refuse_to_fabricate)
    - `messages` JSONB — the canonical encoding: an array of
      {role, content} in Qwen3 chat format (system/user/assistant).
      This is the industrial SFT interchange shape (HF/OpenAI style).
    - `text` TEXT — the same example pre-rendered through the Qwen3
      chat template: the exact string the trainer tokenizes.
    - `token_count` INT — len(tokenizer(text)) at load time.
    - `source` JSONB — generator id + seed parameters (angles, file
      shapes, counts) so every example is reproducible.
    - `verified` BOOLEAN + `evidence` JSONB — for program/script/ssh
      examples: the demonstration was EXECUTED at generation time;
      evidence holds the real exit status and printed output the
      assistant turn reports. Unverified examples are never loaded.
    - `split` — 'train' | 'eval' (eval rows frozen at first load;
      the held-out drills from SCOPE.md live here and never train).
    - `content_hash` TEXT UNIQUE per dataset — sha256 of messages;
      dedup is a database constraint, not a hope.
  - `failure_census` — counts from Gwen's 369 archived attempts by
    failure mode (fence, syntax, invented API, fabrication, ...):
    the sizing input for category proportions, kept with the data.

## Generation + load pipeline

1. Generators (here on the VM) produce examples per category,
   parameterized from seeds — angles, log shapes, service lists,
   planted facts — so memorizing an answer cannot pass the eval.
2. Every program/script/ssh demonstration is executed before load
   (python via subprocess; shell/ssh via the tutor's own harness
   posture against fixtures/the lab). Output + exit code are stored
   as evidence; failures are discarded, never loaded.
3. Load: a generated SQL/COPY stream is piped through the established
   WSL channel into psql (`-d gwen_training`). Idempotent per dataset
   version: re-running a load inserts nothing twice (content_hash).
4. Export for training: `export_dataset.py` reads a dataset version
   and writes JSONL (one {"messages": [...]} per line, train split)
   + a manifest with counts and the eval split held out.

## Real-database families (Kit, 2026-11-02)

Kit: "We could use our R Theory database, which is already encoded,
and the Bible project makes for a good database for normalization
exercises and database enhancements." Two lab databases now sit
alongside `gwen_training` on the same server (copies — the live
`rtheory` and `bible` databases are never written by drills):

- **`gwen_lab_rtheory`** — full clone of the live `rtheory` DB
  (46 MB; theorems 1,141, terms 283, theorem_deps 199, prose 141).
  Source family **sql_query**: she writes a SQL query for a stated
  question (counts by status_code, dependency lookups, term/theorem
  joins), the tutor runs it read-only, printed rows are the evidence.
  Keys are computed from the clone at generation time.
- **`gwen_lab_bible`** — the FLAT v1 Bible shape, Genesis slice,
  extracted from `bible.db` v1: books 39, words 17,676, kjv_words
  38,262, ylt_verses 1,533, lexicon 3,000 (capped sample). Deliberately
  denormalized — it carries the eight documented v1 sins
  (`bible-project/schema_v2.md` §1): no FKs, (book, chapter, verse)
  repeated on every row, duplicated affix columns, derived columns
  stored as source, inlined strongs/morph TEXT, 1NF blob columns in
  lexicon, missing PKs, invisible orphan verses. Source families:
  - **normalization**: identify one sin in a stated table and write
    the SQL that fixes a bounded slice (extract a lookup table, build
    the verses table, split a blob column), with before/after counts
    as evidence. The live v2-shaped `bible` DB is the known-good
    reference for keys.
  - **db_enhancement**: add a PK/FK/index/view to the lab copy and
    prove it by query (constraint present, query returns the keyed
    result, row counts unchanged).
  Genesis verification keys (computed 2026-11-02 from the source):
  distinct (chapter, verse) — words 1,533, ylt 1,533, kjv 1,533,
  UNION 1,534, exactly 1 ylt orphan verse; distinct strongs in
  Genesis words 1,754; distinct morph 996; 1 word with no morph.

These families extend the tool-use curriculum to SQL: write the
query/script → tutor runs it → printed output is the evidence →
prediction before the run → hand-typed results are fabrication.

## Math-tool families (Kit, 2026-11-02)

Kit: "Let us also set up math tools like wolfram LiE and sympy."
Status, probed live 2026-11-02:

- **sympy 1.12** — installed on the tutor VM; Gwen's python harness
  (`bin/run-gwen-script.py`) already runs it. Category `sympy_program`
  (symbolic drills: factor/simplify/solve/integrate with printed
  results checked against the generator's own sympy computation).
- **LiE** — the established workflow (`~/workspace/lie-workflow/
  lie_dispatch.py`, both engines AGREE-verified live 2026-11-02:
  dim([1,0,0,1]) in A4 = 24, grade proved). New tutor harness
  `bin/run-gwen-lie.py` routes her ```lie blocks through the dispatch
  (native engine, grade checked, by default; --proved for both
  engines). Category `lie_computation` (dims, branchings, tensor
  products with dim-sum evidence).
- **Wolfram Language** — engine binaries present (Wolfram Engine
  15.0, `~/workspace/wolfram/wolframscript.sh`) but NOT LICENSED on
  this VM incarnation ("No valid password found", probed 2026-11-02):
  activation is bound per machine incarnation, and the standing remedy
  is Kit's — free both keys via the System Transfer form first, then
  interactive sign-in activation. New tutor harness
  `bin/run-gwen-wolfram.py` is built and correctly reports
  `SCRIPT_EXIT: ENGINE_NOT_LICENSED` (a tutor-side state, never her
  failure). Category `wolfram_program` is DESIGNED but its examples
  cannot be execution-verified — so nothing loads — until activation
  lands. Drill convention: Print[...] every claimed value; and the
  audit's gotcha stands: `1e-8` in a .wl file is `1*e - 8`, write
  `1*^-8`.
  **UPDATE 2026-11-03: activation landed on the LAPTOP.** The staged
  Engine 15.0 tree in the lampy distro was activated by Kit
  (2026-11-03, hotmail sign-in; both keys freed first) after the tutor
  side set `WOLFRAMSCRIPT_KERNELPATH=/usr/local/Wolfram/WolframEngine/15.0/Executables/WolframKernel`
  via `wolframscript -configure` (the staged WolframScript cannot
  auto-locate the kernel). Verified from the tutor side the same
  morning: mathpass present, kernel computes (`2+2` = 4,
  `Integrate[x^2, x]` = x^3/3, version 15.0.0). So `wolfram_program`
  examples CAN now be execution-verified — against the DISTRO engine
  via the kitco wrapper (root), not this VM's still-unlicensed copy.
  **Offload build (Kit's directive, 2026-11-03):** all Wolfram work now
  routes through `~/workspace/wolfram/wolfram_dispatch.py` (stdin-pipe
  transport, base64 payload; wolframscript invoked with stdin from
  /dev/null — it otherwise eats the rest of a piped script), and the
  tutor harness `bin/run-gwen-wolfram.py` is REPOINTED at the dispatch
  (verified live: SCRIPT_EXIT: 0, real kernel output; transport failure
  reports ENGINE_UNREACHABLE, a tutor-side state). Dataset-generation
  verification legs default to the laptop too where a laptop leg exists
  (Wolfram, LiE, the PG databases, sympy 1.14 in the distro); always-on
  cron automation stays on this VM for reliability.

## Volumes (v1)

~800–1,500 train examples sized by the failure census:
python_program ~35%, shell_script ~20%, ssh_drill ~15%,
verbatim_capture ~10%, evidence_report ~10%, refuse_to_fabricate ~10%.
Eval: ~40 frozen examples incl. the fresh-angle tool1-shape drills.

## Status (2026-11-04): v1 BUILT

- `generate_dataset.py` (finetune venv: sympy + the real Qwen3
  tokenizer, vocab 151,669) generates seeded candidates, bulk-stages
  every demonstration into the calc pipeline as
  requested_by='dataset-generator', and keeps only examples whose
  printed output matches an independently computed key (SQL keys are
  computed from the lab copies themselves in a pre-pass). Two batches
  (seeds 20261104/20261105) → **382 unique verified examples** in
  `gwen_training.examples` under dataset `gwen-sft-v1`:
  python_program 104, sympy_program 87, sql_query 70,
  wolfram_program 59, evidence_report 51, refuse_to_fabricate 11.
  Splits frozen at load: train 341 / eval 41.
- `load_dataset.py` is idempotent (content_hash); `export_dataset.py`
  runs the query inside the distro (long base64 through the chat
  transport folds and corrupts — do not reintroduce blob transport)
  and writes `exports/gwen-sft-v1/{train,eval}.jsonl` + manifest;
  line counts verified equal to the DB counts.
- Construction-verified (not execution-verified) categories:
  evidence_report (composed by the generator from real pipeline
  outputs) and refuse_to_fabricate (12 templates; asserts no
  uncomputed numbers). Everything else is execution-verified.
- Deferred families: shell_script, ssh_drill, verbatim_capture,
  normalization, db_enhancement, lie_computation (they need the tutor
  harnesses/fixtures or lie_dispatch batch runs). The
  `failure_census` table is not yet populated. Design volume
  (800–1,500) is reached by more seeds + those families; dedup means
  each new seed adds uniques at a declining rate.
- Wolfram gotcha found by the checker: `NumberForm[...]` inside
  Print stays unevaluated — print `N[value, 10]` instead.

- Private experiment data on Kit's own stack; the public Lampy
  product never bundles it (Kit 2026-10-05).
- No R Theory theorem content as fact: drills teach procedure.
- The dataset is an input to the SCOPE.md experiment; its eval split
  is the pre-registered yardstick, unchanged after first load.
