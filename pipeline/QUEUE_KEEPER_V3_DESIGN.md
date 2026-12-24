# Queue-keeper v3 — self-regenerating backlog design

Status: DESIGN ONLY, prepared 2026-11-04. Not built, not enabled.
Awaiting Kit's ruling (proposal already in front of him in the
Consolidation chat, 2026-11-04T19:02Z). A "yes" should be turnkey:
implementation is a generator swap inside the existing keeper, no new
machinery.

## Why v3

Both fixed backlogs were outrun by the laptop, with the estimates
corrected on the record both times:

- v1: 18 slices / 43 jobs — drained in ~20 minutes (claimed "days").
- v2: 387 slices / 453 jobs — drained in ~4 h 20 min (claimed "most of
  a day, plausibly longer").
- Totals across both: 405 slices / 496 jobs staged, zero keeper
  failures (queue_keeper_state.json: slices_done 405, jobs_staged 496).

Conclusion: any fixed, hand-authored list will be outrun. v3 mints
slices from generators instead of consuming a list.

## What changes vs v2

Only the backlog source. Everything else is inherited unchanged:

- Feeder: `queue_keeper.py`, LOW_WATER 3, TARGET 8, by="queue-keeper".
- Poller: existing hook every ~5 min, silent on routine passes.
- Results: through the normal hourly pipeline digest, as now.
- Scope guardrails (unchanged, hard): CHECKED-scope census/prescan
  evidence only; SQL slices are read-only snapshots against the lab
  copies only; no live-DB writes; no parked gap-closer gaps; no paused
  ladders (the W′ strip-doubling and flip-locus α₋/α₊ extensions stay
  frozen per Kit's 2026-11-03 ruling); LiE is not a pipeline kind.

## Generators (the v2 families, made inexhaustible)

1. **Phased Cayley-family censuses** — precision cycles through
   50/80/100/120/150/200 digits, grid 1600/3200/6400 points per
   quadrant, phase drawn from the seed stream so no grid repeats.
   Caps: 200 digits, 6400/quadrant (v2's maxima — not raised).
2. **Phased Steepi derivative censuses** — same precision/grid/phase
   pattern.
3. **Seeded core-operator identity slices** — reciprocal pairs, the
   cos(2x) law, the run-1844 elliptic identity, the settled co-una
   expansions (cur = −urx, cup = −uxp), the slope closed form, the QI
   factor-return derivative laws; fresh random points per seed.
4. **Seeded Wolfram cross-checks** — same identity families, Wolfram
   kind, independent-engine confirmation.
5. **Derivative towers** — tan/cot and Cayley towers; order escalates
   to the v2 cap of 40, then resets to a low order with a fresh seed
   (escalation is cyclic, never unbounded).
6. **Sage towers and special-angle exact checks** — new angle sets
   drawn from the seed stream.
7. **Recheck slices** — independent re-runs of earlier batches
   (including counted sweep runs' prescans) at fresh points.
8. **Lab-DB snapshots** — read-only, lowest frequency in the mix.

Families interleave round-robin so coverage stays mixed, as in v2.

## Non-repetition

State file gains a minted-tuple ledger: every slice is keyed by
(family, precision, grid, phase/seed, tower order). The generator
never mints the same tuple twice; the seed stream is a counter under
a fixed master seed, so the sequence is reproducible and auditable —
"infinite" means unbounded count, not unrecorded randomness.

## Stop conditions (any one stops the keeper and reports once)

- Kit says stop (the normal case — v3 runs until told otherwise).
- Laptop unreachable on 3 consecutive polls (existing behaviour).
- **Any keeper job FAILs.** v1+v2 ran 496 jobs with zero keeper
  failures, so a failure is a signal, not noise: pause minting,
  report the job id and its stored output in the Consolidation chat,
  and wait for a ruling instead of minting around it.
- A slice generator raises or produces a payload that fails a local
  syntax check before staging: same pause-and-report path.

## Cost

Laptop CPU only, no outside spend. The queue's other lanes (sweep,
gap-closer, Gwen) keep priority in practice because the keeper only
tops up to TARGET 8 when depth falls below LOW_WATER 3 — it fills
idle capacity, it does not compete for it.

## What a "yes" does

1. Implement the generator swap + minted-tuple ledger in
   queue_keeper.py (v2 list code path retired, state migrated).
2. Smoke pass: stage one slice per family, verify all PASS from
   stored outputs (not summaries) before enabling the poller.
3. Re-enable the hook; first automatic refill verified live.
4. Report once in the Consolidation chat: families live, caps,
   stop conditions, and the measured first-hour burn rate — stated
   as measured, not estimated.
