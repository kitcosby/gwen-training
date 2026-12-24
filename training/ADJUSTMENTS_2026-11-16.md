# Gwen training adjustments — 2026-11-16

Authority: Kit, main chat, 2026-11-16 13:12 PT — "Please feel at liberty
to adjust Gwen's training as you see fit." Adjustments below are
operational, inside Pedagogy v2's own rules; the adopted design and its
pre-registered criteria are NOT amended by this note.

## State at decision time (skills_matrix.json, read live)

- S1 transcription: L1, 8 loops total. Not plateaued.
- S2 program discipline: L3, 484 loops, 202 at level. PLATEAU (fired
  2026-11-14).
- S3 single-operation programs: L1, 91 loops, recent history 7/10 clean.
  Not plateaued.
- S4 output reading: L3, 207 loops, 201 at level. PLATEAU (new since
  the S2 report).
- S5 verdict discipline: L3, 205 loops, 201 at level, fail streak 32.
  PLATEAU (new since the S2 report).
- S6: locked (unlock requires S2–S5 at L0; unreachable on this record).

Three of five skills have now fired the Pedagogy v2 §8 plateau rule:
200 loops at one level without advancement = the capacity signal for
scaffolded elicitation on those skills.

## Adjustments made

1. **Plateaued skills stay unfed — confirmed, no change needed.**
   loop_driver.py focus selection (line ~665) already builds the focus
   pool from non-plateaued skills only, falling back to all skills only
   if every skill is plateaued. Verified in source 2026-11-16. The
   live pool is {S1, S3}. No driver edit made; the gwen-tutor cron body
   is unchanged (its "never edit the driver" rule for the worker
   stands).

2. **Effort routes to the fine-tune** (Pedagogy v2 §8's prescribed
   response to a plateau). Census verified in gwen_training
   2026-11-16: gwen-sft-v1 = 382 examples (2026-11-04), gwen-sft-v2 =
   195 (train 171 / eval 24; by category S1 6, S2 133, S3 37, S4 11,
   S5 8) — 577 total against the 800–1,500 design volume, ~223 clean
   examples short of the floor. gwen-sft-v2 exported to
   ~/workspace/gwen/finetune/exports/gwen-sft-v2/ (train.jsonl,
   eval.jsonl, manifest.json) with a new exporter,
   export_dataset_v2.py, on the direct Lampy node route (the v1
   exporter still points at the retired kitco/WSL hop and was left
   untouched). Export counts verified against the database.
   The census keeps accumulating from S1/S3 sessions. The LoRA run
   itself remains idle-time work (Kit, 2026-11-04) and was NOT started.

3. **Session shape unchanged**: 4 loops / 1200s budget per 30-min
   session, speech rules unchanged.

## Deliberately NOT changed

- **Verify bank rotation** — Pedagogy v2 §6 keeps it running unchanged
  as the independent measuring instrument; training never touches it.
  Its record stands as measured: four straight rotations at 1/9
  verified-or-verdict-correct against the ≥4/9 bar.
- **Pre-registered criteria** — the 400-loop L0 half remains
  UNSCORABLE (no skill reached L0), so no capacity verdict is entered
  on the combined criteria. The three plateaus are recorded as
  per-skill capacity signals under §8, nothing stronger.
- **GPT queue task 22** (per-loop checkpointing, bounded ask-channel
  retry with the timeout/refusal distinction, cause-of-death as a
  first-class digest field) — still GPT's design lane; not pre-empted
  here. The ask channel remains the largest single source of lost
  loops; sessions that grade zero are reported as zero.
