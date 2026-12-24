# Training program metrics dossier — Lampy administrator training (Gwen, Dee, Quinn, Dex)

Assembled 2026-12-24 for a future white paper. **Every figure below was
recomputed from source in this run** by `extract_metrics.py` (same
folder; raw output in `extract_output.json`; raw tables in
`verification_rotations.csv`, `manual_outcomes_by_era.csv`,
`study_outcomes_by_kind.csv`). Nothing is copied from a chat summary or
a worker report. Where two sources disagree, both figures are stated
in *Known limitations* — nothing is smoothed over.

## Program timeline (dates verified from the cited records)

| Date | Regime change | Record |
|---|---|---|
| 2026-11-03 | Independent verification pipeline begins (9-task bank, hidden keys) | `pipeline/verification_ledger.md` first entry; `training/PEDAGOGY_V2.md` |
| 2026-11-04 | Fine-tune dataset `gwen-sft-v1` generated and loaded (382 verified examples) | `finetune/DATASET_DB.md` |
| 2026-11-06 | **Pedagogy v2 adopted** (loop driver; skills S1–S5, S6 locked) | `training/PEDAGOGY_V2.md` status line |
| 2026-12-08 | **Manual-database regime**: manual DB built; tutor cron switched from loop driver to manual tasks | `manual/TRAINING_SWITCH.md` |
| 2026-12-14 | **Dee enrolled** (second student); **study group goes live** | `training/CLASS.md`; `~/memory/people/dee.md` |
| 2026-12-18 | **Retool** (task splits, report templates + drills, study key fix, Dee lookup scaffold, verdict drills) | `training/RETOOL_2026-12-18.md` |
| 2026-12-21 | **Variation ladder + lesson retirement** (3 clean runs retire a task per student) | `training/VARIATION_LADDER_2026-12-21.md` |
| 2026-12-23 | **Driver hardening** (all counters derived from append-only logs; write-then-readback state) | `training/DRIVER_HARDENING_2026-12-23.md` |
| 2026-12-23 | **Knowledge dataset built** (networking + sysadmin reference facts) | `knowledge/README.md` |
| 2026-12-24 | Knowledge DB load verified; **student memory sessions** (artifact-ledger hive) built; **social sessions** and **20% time** (self-directed) added to the study cycle; **Quinn and Dex enrolled** (class of four); **SQL reference domain + SQL curriculum tasks** added; WSL memory cap raised 5 GB → 6 GB (swap 2 GB → 4 GB) | `knowledge/README.md` v2 section; `training/CLASS.md`; `training/memory_log.md`; `~/memory/people/dex.md` |

## Verification program (source: `pipeline/verification_ledger.md`)

Ledger totals at extraction: **373 cycle entries — 215 graded, 158
INCOMPLETE** (infrastructure only; INCOMPLETE never advances the
rotation). Graded outcomes: VERIFIED 18, PROGRAM_MISMATCH 189,
VERDICT_MISMATCH 8 (these all-ledger totals include the three pre-v2
baseline passes below).

### Rotations (numbered series of the Pedagogy-v2 test)

A rotation = one graded pass through the 9 bank tasks. The numbered
series begins with the first pass starting on the v2 adoption day
(2026-11-06 18:08); see *Known limitations* #3 for the three earlier
baseline passes in the ledger.

| Rotation | Graded | VERIFIED | Dates |
|---|---|---|---|
| 1 | 9 | 1 | 2026-11-06 → 11-08 |
| 2 | 9 | 0 | 2026-11-08 → 11-11 |
| 3 | 9 | 1 | 2026-11-11 → 11-12 |
| 4 | 9 | 1 | 2026-11-13 → 11-13 |
| 5 | 9 | 1 | 2026-11-14 → 11-14 |
| 6 | 9 | 0 | 2026-11-15 → 11-15 |
| 7 | 9 | 1 | 2026-11-15 → 11-17 |
| 8 | 9 | 1 | 2026-11-17 → 11-18 |
| 9 | 9 | 1 | 2026-11-18 → 11-20 |
| 10 | 9 | 1 | 2026-11-20 → 11-22 |
| 11 | 9 | 1 | 2026-11-22 → 11-24 |
| 12 | 9 | 2 | 2026-11-24 → 11-25 |
| 13 | 9 | 0 | 2026-11-25 → 11-26 |
| 14 | 9 | 1 | 2026-11-26 → 11-27 |
| 15 | 9 | 0 | 2026-11-27 → 11-29 |
| 16 | 9 | 0 | 2026-11-29 → 12-05 |
| 17 | 9 | 1 | 2026-12-05 → 12-10 |
| 18 | 9 | 0 | 2026-12-10 → 12-12 |
| 19 | 9 | 0 | 2026-12-13 → 12-15 |
| 20 | 9 | 2 | 2026-12-16 → 12-20 |
| 21 (in progress) | 7 | 1 | 2026-12-21 → 12-23 (on v08, Gwen's turn) |

**No closed rotation met the pre-registered ≥4/9 bar.** Best results:
2/9 (rotations 12 and 20). Numbered-series totals: 187 graded,
16 VERIFIED.

Per-task VERIFIED (numbered rotations 1–21): v01 1, v02 1, v03 0,
v04 0, v05 4, v06 7, v07 2, v08 0, v09 1.
Per-student VERIFIED (numbered): Gwen 13, Dee 3 (v02 and v06 in
rotation 20; v07 in rotation 21 — rotation 21's only VERIFIED so far).
All-ledger variants (including baseline passes): 18 VERIFIED total;
per-task v01 1, v02 1, v03 0, v04 1, v05 5, v06 7, v07 2, v08 0, v09 1;
per-student Gwen 15, Dee 3.

## Manual curriculum (source: `training/manual_log.md`; DB read-back)

**163 sessions**: CLEAN 24 (14.7%), FAILED 134, INCOMPLETE 4,
ASSISTED 1 (see limitation #5). Per student: Gwen 113 sessions,
24 CLEAN (21.2%); Dee 50 sessions, 0 CLEAN. (Collaborative, not
competitive — figures are reported per student because the white paper
needs them, never as a ranking in the program itself.)

Clean rate by era (calendar-date eras):

| Era | Sessions | CLEAN | Clean rate |
|---|---|---|---|
| Before retool (< 2026-12-18) | 100 | 20 | 20.0% |
| Retool (2026-12-18 → 12-20) | 35 | 2 | 5.7% |
| Ladder (≥ 2026-12-21) | 28 | 2 | 7.1% |

Read the era split honestly: the pre-retool figure is Gwen-heavy
(82 of 100 sessions, all 20 CLEANs hers) on the original 24-task set;
the retool simultaneously split tasks, added harder connector series,
and enrolled Dee in the rotation. The dossier does not claim a
like-for-like decline.

Retirements (3-clean rule, from `manual_state.json`, which the
hardened driver derives from the log): **Gwen 6 tasks** —
check-lab-bible-counts, check-lab-rtheory-counts, check-pipeline-runner,
check-postgres-activity, check-recent-failures, check-disk-usage-logs
(five seeded at the ladder build from prior cleans; check-disk-usage-logs
retired by a post-build RETIREMENT log line, 2026-12-23). **Dee 0.**

Curriculum size (DB, `gwen_training`): **35 tasks, 115 steps,
136 report rows**; knowledge tables in the same schema: 48 docs,
220 facts.

## Study group (source: `training/study_log.md`)

**106 sessions.** By kind: work 104 (redo 52, drill 52), social 1,
self-directed 1. Work outcomes: **CLEAN 21, FAILED 83** (clean rate
20.2% of work sessions). The single social session (2026-12-24,
Dee + Gwen, 6 turns, transcript in `social_log.md`) and the single
self-directed session (2026-12-24, Gwen, knowledge choice, ungraded by
design) are the first of their kinds under the 5-round cycle
(3 work / 1 social / 1 self-directed) adopted the same day.
Clean-exchange census file: **21 lines** — matches the CLEAN count
exactly.

## Loop era — Pedagogy v2 (sources: `skills_matrix.json`, `loop_log.md`)

Final state at retirement of the loop driver (2026-12-08):
**864 sessions, 2,840 loops** (matrix totals; the log holds exactly
2,840 loop records: 1,068 CLEAN, 1,772 FAIL, plus 485 INCOMPLETE
session lines).

| Skill | Final level | Loops | Plateau |
|---|---|---|---|
| S1 transcription | L2 | 1,584 | no |
| S2 program discipline | L3 | 484 | **yes — 2026-11-14 06:36** |
| S3 single-operation programs | L1 | 360 | no |
| S4 output reading | L3 | 207 | **yes — 2026-11-15 10:30** |
| S5 verdict discipline | L3 | 205 | **yes — 2026-11-16 13:01** |
| S6 composition | locked (never unlocked) | — | — |

## Datasets

**gwen-sft-v1** (DB read-back from `gwen_training.examples`,
dataset_id 1; agrees exactly with the export manifest): **382 examples
— train 341, eval 41.** By category: python_program 104,
sympy_program 87, sql_query 70, wolfram_program 59, evidence_report 51,
refuse_to_fabricate 11.

**Loop census / gwen-sft-v2**: DB holds **1,060 examples** under
dataset_id 3. The census JSONL holds 1,068 rows but only 1,060 unique
content hashes — the 8-row gap is duplicate rows in the JSONL
(S1 +6, S4 +2); after dedup the two sources agree exactly. The
`gwen-sft-v2` *export manifest* (195 examples) is stale against the DB
— see limitation #4.

**Knowledge dataset** (from `knowledge/facts.jsonl`, verified against
the DB): **220 facts — networking 94, sysadmin 78, sql 48**; 48 source
docs. Exports (manifests; examples NOT loaded into the examples DB,
pending review): v1 = 516 examples (train 472 / eval 44) from 172
facts; v2 = 660 examples (train 589 / eval 71) from all 220 facts.

**Study census**: 21 rows, 21 unique (all `study_exchange`).

## Memory hive (DB read-back, `artifact_ledger`)

One shared pair of tables (`work_memories`, `personal_memories`), rows
keyed by actor. Totals: **49 work memories, 10 personal memories.**

| Actor | Work | Personal |
|---|---|---|
| kit | 1 | 1 |
| Muse | 10 | 1 |
| gpt | 4 | 1 |
| gemini | 1 | 1 |
| grok | 8 | 1 |
| deepseek | 14 | 1 |
| gwen | 8 | 1 |
| system | 0 | 0 |
| dee | 1 | 1 |
| quinn | 1 | 1 |
| dex | 1 | 1 |

Students' subtotal: 11 work memories (Gwen 8, Dee 1, Quinn 1, Dex 1),
4 personal (one each). The students' rows begin 2026-12-24 (Dee and
Gwen at the memory system's build; Quinn and Dex at enrollment).

## Models and hardware (Ollama `/api/tags` read-back, 2026-12-24)

| Student | Model | Family | Params | Quantization | Size (bytes) |
|---|---|---|---|---|---|
| Gwen | gwen:latest | qwen3 | 751.63M | Q4_K_M | 522,655,295 |
| Dee | deepseek-r1:1.5b | qwen2 | 1.8B | Q4_K_M | 1,117,322,768 |
| Quinn | qwen3:0.6b | qwen3 | 751.63M | Q4_K_M | 522,653,767 |
| Dex | dex:latest | qwen2 | 1.8B | Q4_K_M | 1,117,327,347 |

Measured hardware data point (Dex, 2026-12-24; records in
`training/CLASS.md` and `~/memory/people/dex.md`): the same weights in
full-precision BF16 generated at **0.08 tokens/s** (a 32-token probe
took 400 s; the standard 480 s ask timed out) and were unusable for
training; quantized to Q4_K_M the model measures **17.01 tokens/s**
and answered its enrollment smoke ask in ~35 s. The BF16 GGUF and the
original safetensors are retained on disk as master copies.

Platform: laptop with 12th Gen Intel Core i3-1215U (integrated Intel
UHD graphics only, no discrete GPU), host RAM 7.68 GB; the WSL distro
runs the whole stack (PostgreSQL, James mail, Ollama, pipeline) under
a memory cap raised **5 GB → 6 GB** on 2026-12-24 (swap 2 GB → 4 GB);
extraction-time MemTotal read 6,069,916 kB, consistent with the 6 GB
cap.

## Known limitations and discrepancies (disclosed, not smoothed)

1. **2026-11-14 tutor-log vs loop-log discrepancy — UNRESOLVED.**
   For the same prior-24h window, the tutor-log summaries report
   32 sessions / 76 loops graded / 19 clean, while the loop-log detail
   shows 23 CLEAN + 67 FAIL (= 90 graded) + 36 INCOMPLETE session
   lines. Both figures stand in the record (daily note of 2026-11-14);
   they were never reconciled to a single number, and no later report
   silently picked one.
2. **The 400-loop criterion is unscorable.** Pedagogy v2's
   pre-registered L0-based measures cannot be scored: **no skill ever
   reached L0** (final levels L2/L3/L1/L3/L3; S6 never unlocked). This
   is stated exactly; it is not rounded into a capacity verdict.
3. **Rotation numbering offset.** Counted naively, the ledger holds
   23 v09-terminated graded passes plus the current partial pass. The
   numbered series (rotations 1–20, current 21) counts the last 20
   completed passes, starting with the pass that began 2026-11-06
   18:08, the Pedagogy-v2 adoption day. The three earlier baseline
   passes (2026-11-03 → 11-06; VERIFIED 0, 2, 0) are listed as
   PRE-1..3 in `verification_rotations.csv`; the first contains a
   duplicate graded v01 attempt (10 graded entries). Per-task and
   per-student VERIFIED counts are given in both variants in this
   dossier so a reader can recount either way.
4. **Census/export drift, partially reconciled.** (a) loop census:
   JSONL 1,068 rows vs DB 1,060 examples — reconciled exactly by
   content-hash dedup (8 duplicate JSONL rows). (b) The gwen-sft-v2
   export manifest (195 examples) is **stale** against the live DB
   count (1,060): the export was generated early and never refreshed.
   Do not cite the v2 export figures as current. The v1 export and DB
   agree exactly.
5. **A fourth manual outcome value exists.** One session (Dee,
   2026-12-15, check-ollama) is logged with outcome=ASSISTED rather
   than CLEAN/FAILED/INCOMPLETE. It is counted separately in
   `manual_outcomes_by_era.csv`; totals include it.
6. **Small-n newest regimes.** Social sessions, self-directed
   sessions, the SQL curriculum tasks, and Quinn's and Dex's
   participation each have at most one day (in several cases one
   session) of data at extraction. Their counts are exact; no trend
   should be drawn from them yet.
