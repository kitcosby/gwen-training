# Gwen — Pedagogy v2 (proposal, 2026-11-06)

Status: ADOPTED by Kit 2026-11-06 (Lampy chat, options widget):
"Adopt Pedagogy v2 — build the loop driver and start it." Implementation:
`~/workspace/gwen/pipeline/loop_driver.py` + `~/workspace/gwen/training/skills_matrix.json`;
the gwen-tutor cron is repointed to loop sessions. The two blocked tracks
(mv-tool1, ss-brief) are parked as S6 graduation exams per §6.

## 1. Why a new pedagogy — the evidence

The old pedagogy's unit of training is the whole brief, retried from a new
"teaching approach" each time (13-approach ladder), with a summative rubric
grade at the end. Two briefs have now exhausted their ladders without
landing (mv-tool1: 14 graded attempts; ss-brief: 13), and the independent
verification bank gives a finer-grained picture of *why*. Across ~30 graded
verify cycles since 2026-11-03 there are exactly 2 VERIFIED (v04, v05,
both 2026-11-04). The failures cluster into six classes:

- **F1 Program crashes.** Her programs die at consistent places (line 13 on
  v07 twice; lines 18/21/24 on v02/v03). Longer programs break more.
- **F2 Empty output.** The program runs but prints nothing parseable
  (numbers {} on v03, v04 attempt 2, v07, v08 three times) — usually
  missing or malformed labeled print lines.
- **F3 Format collapse.** Prose inside the artifact: a PREDICTION line
  inside the program (job 2797, SyntaxError); in the older Notion tracks,
  all-caps rendering burned 9 retries of the identity modules stage on
  case alone — a transcription failure graded as a knowledge failure.
- **F4 Identifier corruption.** `gwen_lab_rtheory.thereoms` for
  `theorems` (v05, 2026-11-06); the SQL "subquery must return only one
  column" (v09).
- **F5 Verdict ungrounded.** When numbers are {} or wrong, she verdicts
  from her estimate anyway (v03, v08 three times; v06 attempt 1 returned
  exactly 199 from her own query and still verdicted SUPPORTS for the
  false 283 claim).
- **F6 Prediction split.** Predictions on memorized facts are exact
  (1141 three times, orphan count 1 twice); predictions on computed math
  are erratic (uxp near-exact once, 2.31 vs key 1.46 another time; kxp
  predicted −2.0 against an actual +2.0). Kit's own calibration
  (2026-11-03): program-writing and mental arithmetic are the weak legs;
  verdicts-from-printed-output are the steadier leg.

Diagnosis: the old design varies the *prompt* on failure (13 angles) but
never varies the *support*, and its unit (a whole brief) lets one weak
sub-skill fail everything and burn the ladder. A frozen 0.6B model cannot
be lectured into a new capability by rephrasing; what prompting can do is
(a) elicit reliably what she can already do, by scaffolding, and (b)
produce exactly the verified examples the fine-tune needs. Pedagogy v2 is
built on those two honest mechanisms.

## 2. The atomic unit: one loop

Every training event is a single loop, in the shape the verification
driver already uses:

1. **Predict** — state the expected printed values before running.
2. **Program** — write one small program (or script/query) that computes
   and prints labeled lines.
3. **Run** — the tutor runs it verbatim through the calculation pipeline;
   printed output is the only evidence.
4. **Quote** — her report quotes the printed lines it rests on.
5. **Verdict** — SUPPORTS / DOES NOT SUPPORT / UNSURE, from the quoted
   lines against the claim. UNSURE is mandatory when the output has no
   numbers (per Kit's 2026-10-23 ruling, UNSURE counts as does-not-support
   for grading, but as a *verdict choice* it is the honest move and is
   scored correct when output is empty).

No loop is longer than one computation. Briefs are not training units;
they are exams (§6).

## 3. The skills matrix (replaces tracks-and-ladders)

Training state is a matrix, not a position in a track: six sub-skills,
each with a scaffold level (§4) and a rolling record of the last 10 loops.

- **S1 Transcription** — copy identifiers, table/column names, and quoted
  lines exactly as given. (Kills F3/F4.) Graded only inside transcription
  drills, never as dressing on other tasks — Kit's "do not ding for
  formatting" ruling stands for reports and prose; exact copying is a
  *skill*, trained and graded on its own.
- **S2 Program discipline** — code only inside the code block; PREDICTION
  outside it; every program ends with the labeled prints the checker
  expects (`lhs =`, `rhs =`, `check_value =`, …). (Kills F2/F3.)
- **S3 Single-operation programs** — one computation per program;
  length discipline (~15 lines). Multi-step work is a chain of loops,
  not a longer program. (Kills F1.)
- **S4 Output reading** — quote the actual printed line before any
  conclusion; numbers in her prose must match the quote character-for-
  character in value. (Feeds F5.)
- **S5 Verdict discipline** — verdict follows the quoted line vs the
  claim, including against her own prediction; traps included (§5).
- **S6 Composition** — chaining loops into a brief-shaped artifact
  (the mv-tool1 / ss-brief shapes). Locked until S2–S5 sit at the free
  level (§4); this is where briefs live now.

## 4. Scaffold fading (replaces the 13-approach ladder)

Each skill is trained at one of four support levels:

- **L3 Worked example** — a complete, correct loop is shown; she
  predicts its output and explains each line's job.
- **L2 Skeleton** — the program is given with holes; identifiers and
  print lines are supplied verbatim in a copy-box; she fills the
  computation only.
- **L1 Template** — fixed header/prints, open body; she writes the whole
  computation.
- **L0 Free** — the bare task, as in the verify bank.

Movement is by evidence, per skill: **3 consecutive clean loops → up one
level; 2 consecutive failures → down one level.** There is no ladder to
exhaust and no blocked state: failure always has a smaller step to
retreat to, and the retreat is automatic, not a Kit decision. Grading at
L0–L2 is best-of-1 (best-of-3 selection masks the very skill being
measured; selection pressure stays in the *assessment* layer only if
Kit wants it there — default: off).

## 5. Failure-class drills and traps

Each failure class F1–F5 gets a drill generator family (same machinery
as the fine-tune dataset generators: seeded, execution-verified, fresh
variants — never items from the verify bank; the bank stays an untouched
test). Roughly one drill in four is a **trap**: the claim is worded so
the plausible estimate is wrong (the v06/v08 shapes — a count that is
not the round number, a value whose sign flips). Traps exist to train
S5: the only way to pass is to verdict from the quoted output.

## 6. Assessment and graduation

- The **verify bank rotation continues unchanged** (2h cycle, hidden
  keys) as the independent measuring instrument. Training never touches
  it.
- **Briefs become graduation exams.** mv-tool1 and ss-brief re-open as
  S6 exams when the matrix shows S2–S5 at L0 with a clean last-10
  record; they are graded once, on the existing 1–4 rubric, pass rules
  unchanged. This replaces the open "resume vs redirect" question with
  a checkable gate; adopting this pedagogy *is* Kit's ruling on those
  two tracks.
- The older curriculum (james-scripts rewrites/live-test, the Notion
  conversions, lesson 5+) is untouched by v2 and stays as Kit left it;
  v2 governs the tool-use line only.

## 7. Training data as a byproduct

Every loop runs through the calculation pipeline exactly like dataset
generation, and every clean loop is already in the dataset's 5-message
exchange format (system / task / program+PREDICTION / real printed
output / quote-and-verdict report). Passing loops append to the SFT
census under a new dataset version, weighted toward her weak classes
(F1–F5 shapes), so seat-time simultaneously (a) elicits reliable
behavior from the frozen model and (b) grows the targeted corpus the
LoRA fine-tune (SCOPE.md) will train on. The fine-tune remains the only
mechanism that changes the model itself; v2 does not promise otherwise.

## 8. Session shape and state

- One skill focus per session; ~6–10 loops per session; short asks
  throughout (the ask channel's intermittent failures — 7+ lost verify
  cycles — punish long generations).
- State lives in a `skills_matrix.json` (skill → level, last-10 record,
  counters) next to the existing tutor state; the tutor cron's speech
  rules are unchanged (speak only at boundaries: level changes on S6
  unlock, exam results, plateau escalation).
- **Plateau rule** (the only new escalation): if a skill sits at the
  same level for 200 loops without a clean streak, the tutor stops
  feeding it and reports to Kit once — that is the capacity signal, and
  it routes effort to the fine-tune instead of burning seat-time.

## 9. Pre-registered success criteria

Judged on the verify bank, which training never touches:

- Within the first 400 training loops: program-crash rate on L0 loops
  below 25%, and zero verdicts issued over empty output (UNSURE
  instead).
- On the next full bank rotation after that: at least 4 of 9 tasks
  VERIFIED or verdict-correct-on-real-numbers (current baseline:
  2 VERIFIED in ~30 cycles).
- If both are missed, the recorded verdict is **capacity**: elicitation
  has hit its ceiling, the census keeps accumulating as fine-tune data,
  and the fine-tune becomes the main line. No silent re-laddering.

## 10. What v2 deliberately keeps

Safety rules and the James test-script boundary; the own-copies rule
(lab DBs only); printed-output-as-evidence with hand-typed numbers =
fabrication; the 1–4 rubric and pass rules for exam grades; "unsure is
as good as does not support" as a grading equivalence; "do not ding for
formatting" for prose; the silence/speech rules; and Kit's standing
ruling that the fine-tune census is idle-time work — v2 sessions are
training, run on the tutor cadence, and the census-byproduct does not
change the census's idle-time status as a standalone activity.

## 11. Implementation sketch (only after adoption)

1. `loop_driver.py` beside `verify_driver.py`: draws a drill (skill,
   level, generator family), runs the loop via `gwen_ask.py` +
   `pipeline_client.py`, machine-grades per-leg (program ran? numbers
   parsed? quote matches output? verdict vs key), updates the matrix.
2. Drill generators for F1–F5 + trap variants, seeded like
   `generate_dataset.py`; keys computed from the lab copies.
3. Tutor cron repointed from the blocked track state to the matrix;
   ss-brief / mv-tool1 parked as exams in the matrix file.
4. First 400 loops run; report against §9.
