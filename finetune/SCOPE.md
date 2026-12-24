# Gwen fine-tune experiment — scope

Kit's directive, 2026-11-01: "The task is to use tools to solve problems."
The math module's core lesson stands as-is — no skeleton bypass, no
grade-and-close. The experiment: teach the model itself the tool-use
behavior, then re-measure on held-out drills.

## The question

Can a LoRA fine-tune of Qwen3-0.6B (Gwen's base) collapse the procedural
failure class that has blocked every recent track — fence discipline,
invented library functions, placeholder text left in code, predictions
inside the code block, hand-typed results — while leaving an honest
measure of what capacity remains beyond procedure?

## Baseline (measured, from the tutor record)

- mv-brief: PASS on retry1 (definitions 8/8, theorems 3/3).
- mv-tool1: 0/14 graded attempts produced a runnable program.
  Failure taxonomy across the 14: unclosed/nested fences (4), assignment
  to function call (3), invented math functions — math.sec/cot/csc (5),
  META separator or placeholder text inside the fence (3), PREDICTION
  inside the fence (4), wrong operator definitions in code (4),
  hand-typed result constants (3). (Attempts carry several each.)
- Earlier tracks, same signature: JSN audit FAIL x13, MBN audit FAIL x14,
  DGN WHY FAIL x13, governor verbatim capture 0/3 in four pilot runs.

## Training data (target ~800–1,500 examples, SFT format)

Storage (Kit, 2026-11-02 — "load the Lampy database with training set
data well encoded"): the corpus lives in a dedicated `gwen_training`
database on the Lampy PostgreSQL 16.10, encoded as chat `messages`
JSONB + pre-rendered text, execution-verified, with a frozen eval
split. pgvector 0.8.0 is available on that server for later
retrieval/dedup tooling. Full design: finetune/DATASET_DB.md.
A `shell_script` / `ssh_drill` category joins the four below (Kit,
2026-11-02: "work with Qwen on ssh and shell scripts" — also now a
live tutor track, lesson-ssh-shell-tools, built the same day).
Two real-database families join as well (Kit, 2026-11-02): `sql_query`
drills against `gwen_lab_rtheory` (a full clone of the live rtheory
DB), and `normalization` / `db_enhancement` exercises against
`gwen_lab_bible` (the flat v1 Bible shape, Genesis slice — the
documented v1 sins are the exercise bank, the live v2 DB the key
reference). Full design in DATASET_DB.md.

Positive demonstrations only — her archive is mostly failures, so correct
examples are generated from the tutor's own answer keys and templates,
parameterized so she cannot memorize answers:

1. **Program drills (largest share).** Prompt: compute named quantities
   with a tool. Response: ONE closed ```python block that defines
   everything from first principles (import math; sec = 1/cos etc.;
   radians conversion), prints labeled lines, then a PREDICTION section
   OUTSIDE the fence. Vary: angles, operator subsets, function families
   (trig, logs, simple stats), label formats, number of outputs.
2. **Verbatim capture drills.** Prompt: reproduce this text exactly.
   Response: the text, byte-exact, nothing added. (Targets LIM-01.)
3. **Evidence-report drills.** Prompt includes a program's printed
   output; response reports ONLY numbers present in that output and
   says plainly what was not measured. Includes "the program failed"
   cases where the correct report is the failure, not invented values.
4. **Refusal-to-fabricate drills.** Prompt asks for a result no tool
   has produced; correct response states it has not been computed and
   offers the program that would compute it.

Her 369 archived attempts serve as the failure census that sizes each
category — not as training text.

## Recipe

- Base: Qwen/Qwen3-0.6B (the HF safetensors matching gwen:latest's
  source; confirm exact base from the gwen Modelfile before training).
- LoRA (r=16, alpha=32, target all linear), 2–3 epochs, lr 1e-4 cosine,
  seq len 1024, bf16 where the hardware allows.
- Merge adapter, convert to GGUF (Q8_0 to stay close to the original
  quantization behavior), import into Ollama as `gwen-ft:latest`.
  Original `gwen:latest` is never modified.

## Hardware (probed 2026-11-01; corrected same day — see note)

- Laptop (toe): 12th Gen Intel i3-1215U, **integrated Intel UHD
  Graphics only — there is NO discrete/NVIDIA GPU** (verified from the
  completed Win32_VideoController probe: a single Intel controller).
  CORRECTION: an earlier draft of this scope, and a chat message to
  Kit, claimed a GTX 1660 SUPER — that was reported before the probe
  result had actually arrived and was wrong. Disclosed to Kit
  2026-11-01; this section is the corrected record.
- Consequence: **training is CPU-only.** For a 0.6B LoRA on ~1–1.5k
  short examples that is slow but real — hours per run, not minutes.
  Short drill sequences (≤512 tokens for most categories) keep it
  bounded.
- Candidate hosts: (a) the lampy distro — 8 vCPUs, torch 2.14.0+cu130
  already installed, 1TB disk free, but **RAM capped at ~3.8GB**
  (.wslconfig) — tight; a cap raise is a small Kit-side edit;
  (b) this VM — 4 cores / 8GB RAM, no torch installed yet, internet
  available for pip. Pick after a 20-example smoke run on each.
- Base model confirmed from gwen's Modelfile: parent `qwen3:0.6b`,
  GGUF Q4_K_M, 751.63M params → train from HF `Qwen/Qwen3-0.6B`
  safetensors.

## Evaluation (held out, decided before training)

Fresh drills she has never seen, run through the existing tutor harness:
1. mv-tool1 with NEW angles (e.g. 25°/50°) — PASS bar identical to the
   original key (runnable, values within ±0.002, diffs ≤ 1e-6,
   PREDICTION outside the fence).
2. A 20-point sweep drill (mv-tool2 shape, smaller set).
3. Verbatim capture: 10 short texts, byte-exact count.
4. Evidence-report: 5 staged outputs incl. 2 failures; scored on
   reporting only what the tool printed.
Success criterion for the experiment: tool1-shape PASS on ≥ 1 of 3
fresh attempts AND zero fabricated numbers across the eval set.
Anything less and the verdict is capacity, not procedure — the honest
answer to "train it or too small" is then: too small for this task.

## Boundaries

- Private laptop experiment only. Public Lampy never bundles a trained
  Gwen (Kit, 2026-10-05). The math module stays blocked until Kit rules
  on the eval results; the tutor does not resume it on its own.
- No training on R Theory theorem content as fact — drills teach
  procedure (compute, run, report), the theorems in eval prompts are
  the same public-to-the-tutor keys already in the lesson files.

## Open items before training starts

- Smoke run (20 examples) on each candidate host to measure real
  step time and memory before committing to a full run.
- If training in the distro: .wslconfig RAM cap raise (Kit's file).
- Kit's go on dataset build + pipeline.
