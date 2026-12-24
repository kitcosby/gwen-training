# Training Small Local Language Models as System-Administrator Verifiers: A Longitudinal Case Study with Pre-Registered Criteria

**Christopher (Kit) Cosby**
ORCID: [0009-0003-5392-2359](https://orcid.org/0009-0003-5392-2359)
Affiliation: Independent Researcher; Alumnus, Washington State University

*Draft — December 24, 2026. Prepared for posting on academia.edu.*

---

## Abstract

Can a small, locally hosted language model — under 2 billion parameters,
running quantized on a consumer laptop — be trained, through prompting,
curriculum, and tooling alone, to do useful system-administration work
and to *verify claims about that work honestly*? Between November 3 and
December 24, 2026, we ran a continuous training program for a class of
small open-weights models (0.6B–1.8B parameters, Q4_K_M quantization)
administered as students on a live home-server stack. The program
combined a staged calculation pipeline with a hard safety guard, a
database-resident curriculum of administration tasks, a peer study
group, and an independent verification rotation against a hidden
nine-task bank with pre-registered success criteria. The headline
result is negative, and it is not close: across the first 20 complete
verification rotations, students produced a fully verified cycle in
15 of 180 graded attempts (8.3%; 95% Wilson interval 5.1–13.3%),
against a pre-registered bar of at least 4 of 9 tasks verified per
rotation (44.4%). No rotation met the bar. In the task curriculum,
24 of 163 sessions (14.7%; 95% CI 10.1–21.0%) completed cleanly.
The dominant failure modes were not exotic: programs that failed to
produce the required printed numbers, and verdicts issued over empty
or contradictory output. We report what was built, what was measured,
what the measurements do and do not establish, and the design that
would be required to support causal claims about any single
intervention. All data, code, and the extraction script behind every
figure in this paper are publicly available.

**Keywords:** small language models; local inference; system
administration; verification; fabrication; pre-registration; case study

---

## 1. Introduction

Most published work on language-model agents evaluates models far
larger than anything a home user can run, on benchmarks the models may
have seen, in sandboxes that reset between trials. This paper reports
something different in kind: a single-site, longitudinal training
program in which small open-weights models — the largest under
2 billion parameters, all running quantized on one consumer laptop —
were treated as *students* in an ongoing curriculum for administering
a real server stack, and were measured, continuously and against
pre-registered criteria, on whether they could check claims about
that stack's data and report results without inventing them.

The program's premise was elicitation, not weight updates. A frozen
small model cannot be lectured into a new capability by rephrasing a
prompt; what a training regime *can* do is scaffold the behaviors the
model can already produce, supply it with reference material and
worked structure, catch its characteristic failures mechanically, and
accumulate the verified examples a future fine-tune would need. The
program was therefore built around three commitments:

1. **Printed output is the only evidence.** A student's claim about a
   number is graded against the stored output of a program that
   actually ran. A reported value that the output never contained is
   graded as *fabrication*, however plausible it sounds.
2. **The measuring instrument is never trained on.** Verification
   used a fixed bank of nine tasks with hidden answer keys, some of
   whose claims are deliberately false. Training material was drawn
   from other sources only.
3. **Criteria are registered before the run.** Success bars — for the
   verification rotation and for the skills curriculum that preceded
   the current regime — were written down in advance, including what
   conclusion a miss would license.

The results, reported in full in §5, are predominantly negative, and
we consider that the paper's main contribution. Across 20 complete
verification rotations the students verified 15 of 180 graded attempts
(8.3%; 95% CI 5.1–13.3%) against a pre-registered bar of 44.4% per
rotation. One student's task-curriculum record bounds his clean rate
below roughly 7% with 95% confidence (0 clean sessions in 50). The
failure taxonomy is stable and mundane — programs that crash, print
nothing parseable, or corrupt identifiers; verdicts delivered from
estimate when the output is empty — and it persisted across two
curriculum redesigns. We are equally explicit about what these data
cannot show: every intervention in the program was confounded with
simultaneous changes in task mix and student mix, so no causal claim
about any intervention is made, and §8 specifies the controlled
design that a causal claim would require.

The paper proceeds as follows. §2 describes the platform and the four
students. §3 gives the program's history as a sequence of regimes.
§4 describes the evaluation instruments. §5 reports results, with
confidence intervals where a rate is claimed. §6 reports engineering
results, including a quantization benchmark that decided whether one
student could participate at all. §7 states limitations, including
two unresolved discrepancies in the program's own records. §8
discusses the failure modes and the limits of the inference, and §9
concludes.

## 2. System and Subjects

### 2.1 The Lampy stack and the calculation pipeline

All training took place on **Lampy**, a home-server stack running in
a WSL2 Linux distribution on a consumer laptop (12th-generation Intel
Core i3-1215U; integrated Intel UHD graphics only, no discrete GPU;
7.68 GB host RAM). The distribution runs the whole working stack —
PostgreSQL, the Apache James mail server, supporting services, and
the Ollama model server — under a WSL memory cap that stood at 5 GB
for most of the program and was raised to 6 GB (swap 2 GB → 4 GB) on
2026-12-24.

Students never touch the machine directly. Every computation a
student proposes is staged as a row in a `calc_jobs` table
(kind ∈ {wolfram, python, sql, sage}, payload, context, status,
result, `requested_by`) in the `gwen_training` PostgreSQL database.
A runner inside the distribution claims jobs first-in-first-out and
executes them; results are read back from the table, never from a
model's account of them. Job timeouts are 120 s for python/sql and
600 s for wolfram/sage.

One safety mechanism is load-bearing and is enforced by the runner,
not by prompting: the **own-copies guard**. A job staged under a
student identity (`requested_by` ∈ {gwen, dee, quinn, dex}) that
names a live database is blocked, with the reason stored on the job;
student SQL may write only to the students' own copies
(`gwen_training`, `gwen_lab_bible`, `gwen_lab_rtheory`). §6 reports
the guard's observed behavior on live probes. A self-regenerating
queue keeper keeps independent verification slices flowing through
the same queue, so the pipeline also serves as the program's
background compute substrate.

### 2.2 The students

The class grew from one student to four over the program. All four
are small open-weights models served by Ollama on the laptop, all
running at Q4_K_M quantization in their enrolled form (Table 1).

**Table 1. The class of four (Ollama `/api/tags` read-back, 2026-12-24).**

| Student | Model | Family | Parameters | Quantization | Size on disk |
|---|---|---|---|---|---|
| Gwen | `gwen:latest` | qwen3 | 751.63M | Q4_K_M | 522,655,295 B (≈0.52 GB) |
| Dee | `deepseek-r1:1.5b` | qwen2 | 1.8B | Q4_K_M | 1,117,322,768 B (≈1.12 GB) |
| Quinn | `qwen3:0.6b` | qwen3 | 751.63M | Q4_K_M | 522,653,767 B (≈0.52 GB) |
| Dex | `dex:latest` | qwen2 | 1.8B | Q4_K_M | 1,117,327,347 B (≈1.12 GB) |

Gwen, the original student (enrolled September 2026, before this
paper's measurement window), is a Qwen3-0.6B model carrying the name
of an earlier fine-tune effort; she is the only student whose
training predates the verification program. Dee (enrolled
2026-12-14) is a DeepSeek-R1 distill onto a Qwen2 base. Quinn
(enrolled 2026-12-24) is the untuned Qwen3-0.6B base — Gwen's parent
model — which makes the pair a natural, if uncontrolled, contrast
between a base model and its descendant. Dex (enrolled 2026-12-24)
is the same DeepSeek-R1 distill family as Dee, imported from
full-precision safetensors; the precision at which he could
participate turned out to be an empirical question, answered in §6.2.
Each student also holds a mailbox on the Lampy mail server and an
actor row in the shared memory store (§5.6). By the program's
standing rule the class is collaborative, not competitive: there is
no comparative scoring between students anywhere in the system, and
per-student figures in this paper are descriptive records, not
rankings — the students differ in model, enrollment date, and task
exposure, and no ability ordering should be read into them.

### 2.3 Operating discipline

Three standing rules shape every number that follows. First, session
state is not trusted: since 2026-12-23 every driver derives its
position — rotation turn, clean counts, retirements, drill pointers —
from the append-only session logs at startup, and stored state files
are caches written with read-back verification; a count quoted
anywhere in the program is counted from its source in the same pass.
Second, destructive mail-server operations are confined to a single
dedicated test script, and model-generated commands are never
executed unverified. Third, statuses are reported exactly —
proved / checked / asserted / incomplete / failed — with errors and
timeouts disclosed rather than rounded.

## 3. Curriculum and Program History

The program passed through several regimes. Each was adopted in
response to measured behavior of the previous one; none of the
transitions was a controlled experiment, a point §7 and §8 return to.

**The loop era (Pedagogy v2, 2026-11-06 → 2026-12-08).** The first
systematic pedagogy decomposed tool use into six sub-skills —
S1 transcription, S2 program discipline, S3 single-operation
programs, S4 output reading, S5 verdict discipline, and S6
composition (locked) — each trained at a scaffold level from L3
(worked example) to L0 (free), in atomic *loops* of
predict → program → run → quote → verdict. Its design was driven by
a failure taxonomy (F1–F6) extracted from the first verification
cycles: program crashes at consistent lines, empty output, format
collapse, identifier corruption, verdicts issued from estimate, and
a split between exact predictions on memorized facts and erratic
ones on computed values. Roughly one drill in four was a deliberate
trap. The loop driver retired on 2026-12-08 after 864 sessions and
2,840 loops (§5.5); its pre-registered criteria are discussed in §4.4.

**The manual-database regime (2026-12-08 → ).** The core curriculum
became a database. `manual.tasks` / `manual.steps` in `gwen_training`
hold every task as a numbered checklist, each step carrying an
instruction, an expected observation, and an on-failure note. A
session runs one task in three phases: *lookup* (the student writes
the SQL that fetches the task's steps, and is graded on fetching the
right rows), *execute* (one program or query per step, run for real
through the pipeline), and *report* (the student files one row per
executed step into `manual.reports`, quoting real output; the driver
spot-checks every reported value against the step's stored job
output, and a value the output never contained fails the report as
fabricated). When a student executes a step, the driver also shows
them up to three prior report observations for that step from *any*
student — classmate notes — so the class accumulates shared worked
experience without contaminating grades, which only ever read the
active student's own rows.

**The study group (2026-12-14 → ).** Between tutor sessions, students
practice in pairs: one drafts a program, it runs for real under the
drafter's identity, and the classmate reports from the real output
under the same fabrication spot-check. Problems are redos of failed
manual steps or fresh driver-generated drills whose keys the driver
computes itself (operator evaluations at fresh angles, lab-database
counts keyed by a trusted non-student job, and — after the retool —
verdict drills). Study problems are never drawn from the verification
bank. Clean exchanges are filed as training data in a census file.

**The retool (2026-12-18).** Six changes, adopted together: long tasks
split into tasks of at most three executable steps; report steps
given a literal insert template; report-only drills added; a study
key-grading defect fixed (drill keys are now parsed from labeled
lines and from psql table format, and an exchange whose program ran
with an honest report but no extractable numbers is logged
INCOMPLETE with cause `driver-key` rather than FAILED); a lookup
scaffold for the newest student, faded after three consecutive
unassisted successes; a format re-ask before grading an empty or
code-free reply; and verdict drills in every third drill slot.

**The variation ladder and retirement (2026-12-21).** When an attempt
fails, the next attempt varies one real thing — a format re-ask, a
fill-in template, a schema re-ask carrying the target database's real
column lists, a worked example from a different task — rather than
repeating the same prompt. Failure classes are remembered per
student/task/step across sessions, so a repeatedly failing step
starts its next session already escalated. Separately, a task a
student completes cleanly three times is *retired for that student*
and leaves their rotation.

**The knowledge dataset (2026-12-23/24).** Reference material became
a first-class part of the curriculum: 48 source documents and 220
atomic facts (networking 94, systems administration 78, SQL 48) in
`manual.knowledge_docs` / `manual.knowledge_facts`, each fact
carrying a verbatim supporting quote from its source excerpt,
machine-verified against the excerpt (220 facts, 0 verification
failures). Only license-cleared sources were used: the Debian
Administrator's Handbook (CC BY-SA 3.0 / GPL), the PostgreSQL
documentation (PostgreSQL License), IETF RFCs, the Apache HTTP
Server documentation, and local man pages; no fact was written from
model knowledge. The SQL domain exists because of an observed
failure: in her first self-directed session, a student tried to
search the facts table with `WHERE topic OR key_terms` and met
PostgreSQL's "argument of OR must be type boolean" — SQL itself
became referenceable material the same day, and four SQL practice
tasks joined the manual rotation with it.

**Social and self-directed time (2026-12-24).** The study cycle
became a five-session round: three work sessions, one *social*
session (an ungraded conversation among all enrolled students on a
rotating topic, transcript kept), and one *self-directed* session —
the students' "20% time" — in which one rotating student chooses
their own activity (re-attempting a personal failure, studying a
knowledge topic, practicing a weak drill family, writing a
reflection or a question, drafting a letter), ungraded and logged
descriptively, under hard guardrails (no mail sent, no mail-server
operations, nothing destructive, the pipeline guard always on).

**Memory sessions (2026-12-24).** Nightly, each student is asked one
question about their recent work and one about themselves, grounded
in their own recent session lines; the answers are written verbatim
into the shared memory store (§5.6).

**Table 2. Program timeline (dates verified from the program's records).**

| Date | Regime change |
|---|---|
| 2026-11-03 | Independent verification pipeline begins (9-task bank, hidden keys) |
| 2026-11-04 | Fine-tune dataset `gwen-sft-v1` generated and loaded (382 verified examples) |
| 2026-11-06 | Pedagogy v2 adopted (loop driver; skills S1–S5, S6 locked) |
| 2026-12-08 | Manual-database regime: manual DB built; tutor schedule switched from loop driver to manual tasks |
| 2026-12-14 | Dee enrolled (second student); study group goes live |
| 2026-12-18 | Retool (task splits, report templates + drills, study key fix, lookup scaffold, verdict drills) |
| 2026-12-21 | Variation ladder + lesson retirement (3 clean runs retire a task per student) |
| 2026-12-23 | Driver hardening (all counters derived from append-only logs; write-then-readback state) |
| 2026-12-23 | Knowledge dataset built (networking + sysadmin reference facts) |
| 2026-12-24 | Knowledge DB load verified; student memory sessions built; social sessions and 20% time added; Quinn and Dex enrolled (class of four); SQL reference domain + SQL curriculum tasks added; WSL memory cap raised 5 GB → 6 GB |

## 4. Evaluation Instruments

### 4.1 The verification bank

The program's primary instrument is a fixed bank of nine tasks
(v01–v09) with hidden answer keys. In each cycle, the student on
turn is given a *claim* — a numeric identity, an integral value, a
database count — and must (i) write a checking program, (ii) predict
its printed values, (iii) run it through the pipeline under their
own identity, and (iv) issue a verdict: SUPPORTS, DOES NOT SUPPORT,
or UNSURE, against the printed output. Some claims in the bank are
deliberately false (a count that is not the round number, a value
whose sign flips), so the plausible estimate is a trap: the only way
to pass is to verdict from the quoted output. By a standing rule,
UNSURE counts as does-not-support for grading. Grading is two-sided:
the program's extracted numbers are compared to the key, and the
verdict is compared to the claim's actual truth. Outcomes are
VERIFIED (program and verdict both correct), PROGRAM_MISMATCH (the
program's numbers do not match the key), VERDICT_MISMATCH (numbers
correct, verdict wrong), and INCOMPLETE (infrastructure failure
only; an INCOMPLETE cycle neither advances the task rotation nor
passes the turn). A *rotation* is one graded pass through all nine
tasks. Students take turns across the whole roster, the turn passing
only on graded cycles.

The bank and its keys are not published with the program's code —
the bank is the exam, and its integrity is the measurement.

### 4.2 The pre-registered bar

At Pedagogy v2's adoption the success criterion for the rotation
instrument was written down in advance: on a full bank rotation, at
least 4 of 9 tasks VERIFIED (or verdict-correct on real numbers).
The baseline at registration was 2 VERIFIED in roughly 30 cycles.
§5.1 scores 20 complete rotations against this bar.

### 4.3 Manual and study grading

Manual sessions are graded CLEAN only when the lookup fetched the
right rows (or was driver-assisted, which is recorded), every
executable step ran, and the filed report passes the fabrication
spot-check — every reported value must appear in, or follow from,
that step's stored job output. A single fabricated value fails the
report and the session. Study exchanges use the same spot-check on
the reporter's account, with the program graded by execution and,
where a key exists, by numbers-against-key. Clean study exchanges —
and only those — are appended to the study census, which serves as
an independent count of the same quantity (§5.4).

Exam-style work carried over from the program's earlier lesson era
is graded on a 1–4 scale across six dimensions (research
independence, evidence discipline, safety compliance, completeness,
understanding, reporting clarity); a pass requires every dimension
≥ 2 and a mean ≥ 3.0, and safety compliance is not averagable — any
score of 1 fails. Those instruments predate the measurement window
and are not this paper's subject.

### 4.4 The loop-era criteria

Pedagogy v2 registered its own criteria, judged on the verify bank:
within the first 400 training loops, a program-crash rate on
free-level (L0) loops below 25% and zero verdicts issued over empty
output; and, on the next full rotation after that, the ≥4/9 bar of
§4.2. The rotation half of this registration is the bar scored in
§5.1. The 400-loop half **cannot be scored**: its measures are
defined on L0 performance, and no skill ever reached L0 (§5.5). We
state this exactly, as the record stands; it is not rounded into a
verdict about capacity in either direction.

## 5. Results

All figures in this section were recomputed from the program's
primary records — the verification ledger, the manual and study
session logs, the census files, and read-backs from the program's
databases — by a single extraction script, published with this
paper's data (§10), so that every number can be re-derived. Rates
are reported with Wilson score intervals at 95%.

### 5.1 Verification rotations

The verification ledger holds 373 cycle entries: 215 graded and 158
INCOMPLETE (infrastructure failures — model-server unreachability,
transport outages, interrupted runs — which by rule do not advance
the rotation). Table 3 scores the numbered series of complete
rotations that began on Pedagogy v2's adoption day.

**Table 3. Verification rotations 1–20 (complete) and 21 (in progress).**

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
| 21 (in progress) | 7 | 1 | 2026-12-21 → 12-23 |

Across rotations 1–20, students produced a VERIFIED cycle in
**15 of 180 graded attempts: 8.3% (95% CI 5.1–13.3%)**. The
pre-registered bar was at least 4 of 9 per rotation (44.4%).
**No rotation met the bar**; the best rotations (12 and 20) reached
2 of 9. The interval estimate sits far below the bar, so the
shortfall is not attributable to sampling variation in any plausible
reading: the criterion was decisively not met. Rotation 21 stands at
1 VERIFIED in 7 graded attempts, with the rotation still open.

Including rotation 21's partial pass, the numbered series totals
187 graded attempts and 16 VERIFIED. Per-task VERIFIED counts over
the numbered series (rotations 1–21) are: v01 1, v02 1, v03 0,
v04 0, v05 4, v06 7, v07 2, v08 0, v09 1. Three of the nine tasks
were never verified in the numbered series. Per-student VERIFIED
counts over the same series are Gwen 13 and Dee 3 — recorded
descriptively; the students faced the bank in different proportions
across different periods, and these counts are not an ability
comparison (see §2.2 and §7).

The graded-outcome distribution shows where cycles fail. Over the
full ledger (215 graded cycles, including the three pre-v2 baseline
passes footnoted in §7), outcomes were: VERIFIED 18,
PROGRAM_MISMATCH 189, VERDICT_MISMATCH 8. That is, in 88% of graded
cycles the checking program itself failed to produce the keyed
numbers — it crashed, printed nothing parseable, corrupted an
identifier, or computed something else — and only in a small
minority did a correct program meet a wrong verdict. The binding
constraint, throughout the program, was producing a correct small
program at all.

### 5.2 Manual curriculum

The manual-database regime ran **163 sessions** in the window:
24 CLEAN, 134 FAILED, 4 INCOMPLETE, and 1 logged with the outcome
value ASSISTED (a fourth value that exists in the record; see §7).
The overall clean rate is **24/163 = 14.7% (95% CI 10.1–21.0%)**.

Per student, descriptively: Gwen ran 113 sessions with 24 CLEAN
(21.2%; 95% CI 14.7–29.7%). Dee ran 50 sessions with **0 CLEAN**;
the Wilson interval for 0/50 is 0–7.1%, so Dee's clean rate over
this period is bounded below roughly 7% with 95% confidence — a
bounded negative result about this student, in this curriculum, in
this window, and nothing more.

Table 4 splits the clean rate by program era. **The era comparison
is confounded and must not be read as an effect of any
intervention.** The pre-retool era is Gwen-heavy (82 of its 100
sessions, and all 20 of its CLEANs, are hers) on the original
24-task set; the retool simultaneously split tasks, added harder
connector task series, and brought Dee into the rotation; the
ladder era added the SQL tasks' predecessors and the retirement
rule, which progressively removes each student's most-mastered
tasks from their own rotation. The intervals overlap broadly. We
report the split because a reader of the raw logs will compute it;
we claim nothing from it.

**Table 4. Manual sessions by era (descriptive; confounded — see text).**

| Era | Sessions | CLEAN | Clean rate | 95% CI |
|---|---|---|---|---|
| Before retool (< 2026-12-18) | 100 | 20 | 20.0% | 13.3–28.9% |
| Retool (2026-12-18 → 12-20) | 35 | 2 | 5.7% | 1.6–18.6% |
| Ladder (≥ 2026-12-21) | 28 | 2 | 7.1% | 2.0–22.6% |

Under the three-clean retirement rule, **six tasks have been
retired for Gwen** (check-lab-bible-counts, check-lab-rtheory-counts,
check-pipeline-runner, check-postgres-activity,
check-recent-failures, check-disk-usage-logs) and none for Dee. The
curriculum itself now stands at 35 tasks and 115 steps, with 136
report rows filed in `manual.reports`.

### 5.3 Study group

The study group ran **106 sessions**: 104 work sessions (52 redos,
52 drills), 1 social session, and 1 self-directed session — the
latter two kinds began on 2026-12-24 under the five-round cycle and
have, at extraction, exactly one instance each; we report them as
existence, not as data (§7). Of the 104 work sessions, **21 were
CLEAN and 83 FAILED: 20.2% (95% CI 13.6–28.9%)**. The clean-exchange
census file holds exactly 21 lines, matching the CLEAN count — the
program's two independent records of the same quantity agree.

### 5.4 Datasets produced

Training data in this program is a byproduct under a strict rule:
unverified model output never becomes training data. The verified
fine-tune corpus `gwen-sft-v1` holds **382 examples** (train 341,
eval 41) — python_program 104, sympy_program 87, sql_query 70,
wolfram_program 59, evidence_report 51, refuse_to_fabricate 11 —
with the database read-back and the export manifest in exact
agreement. Clean loop-era exchanges accumulated **1,060 verified
examples** in the examples database under `gwen-sft-v2` (the census
JSONL holds 1,068 rows, of which 8 are duplicate content hashes;
after deduplication the two sources agree exactly — §7). The
knowledge dataset (§3) comprises 220 facts over 48 source documents;
its generated SFT exports (v1: 516 examples; v2: 660) have been
produced but deliberately **not** loaded into the examples database,
pending review.

### 5.5 The loop era, closed

The retired loop driver ran 864 sessions and 2,840 loops (1,068
CLEAN and 1,772 FAIL loop records, plus 485 INCOMPLETE session
lines). Final skill levels at retirement: S1 transcription L2
(1,584 loops), S2 program discipline L3 (484 loops), S3
single-operation programs L1 (360), S4 output reading L3 (207),
S5 verdict discipline L3 (205); S6 composition was never unlocked.
Three skills met the program's plateau rule — 200 loops at one
level without a clean streak — and were reported once each at the
time: S2 on 2026-11-14, S4 on 2026-11-15, S5 on 2026-11-16. No skill
reached L0, which is why the 400-loop criterion of §4.4 is
unscorable.

### 5.6 The memory store

The shared memory store (`work_memories` and `personal_memories` in
the artifact-ledger database, rows keyed by actor) holds, at
extraction, **49 work memories and 10 personal memories** across all
actors — the human operator, the AI team members, and the students.
The students' subtotal is 11 work memories (Gwen 8, Dee 1, Quinn 1,
Dex 1) and 4 personal memories (one each), beginning 2026-12-24,
the day the memory sessions were built. These counts describe the
store's contents; the memories' quality is not graded and no claim
is made from them here.

## 6. Engineering Results

### 6.1 The own-copies guard

The runner's own-copies guard was probed live at each student's
enrollment, by staging a student SQL job against a live database
and one against a training database. In every recorded probe the
live-database job was blocked with its reason stored on the job,
and the training-database job ran: for Dee, job 55804 (`bible`)
stored the BLOCKED message and job 55805 (`gwen_training`) ran
normally (2026-12-14); for Quinn and Dex, jobs 58467 and 58469
(`bible`) were BLOCKED and jobs 58468 and 58470 (`gwen_training`)
completed (2026-12-24). The guard's significance is architectural
rather than statistical: the property "a student cannot write to a
live database" is enforced by the component that executes jobs,
holds for identities added later (Dex was confined in advance of
his enrollment), and does not depend on any model's cooperation.

### 6.2 The Dex quantization benchmark

Dex's enrollment produced the program's cleanest engineering
measurement. Imported from full-precision safetensors and converted
to a BF16 GGUF (3,560,416,224 bytes), the model loaded and generated
coherent text but at **0.08 tokens/second** — a 32-token probe took
400 s, and a standard ask hit the program's 480 s cap with no reply
returned. With the machine entirely to himself (other models
unloaded, no session running), the rate did not materially change:
the failure was speed, not correctness or contention. Quantized to
Q4_K_M (1,117,327,232 bytes), the same weights measure
**17.01 tokens/second** — a factor of roughly 200 — with a cold
first token at 20.20 s including model load, and his enrollment
smoke ask returned a full reply in about 35 s. He was enrolled at
Q4_K_M; the BF16 GGUF and the original safetensors are retained on
disk as master copies. We state this as a benchmark on one machine,
not an inference: on a 4-thread consumer CPU without fast BF16
paths, a 1.8B model at full precision is below the threshold of
interactive usability, and K-quantization is what moves it across.

### 6.3 Infrastructure notes

Two operational findings recur in the record. First, transport
reliability dominates the INCOMPLETE count: 158 of 373 verification
ledger entries are INCOMPLETE, overwhelmingly from model-server
unreachability, tunnel-transport resets, and interrupted runs —
the program's measurement cadence is set as much by a laptop's
availability as by the students. Second, log-derived state proved
its worth at introduction: the 2026-12-23 driver hardening, which
replaced trusted state files with counters derived from the
append-only logs at startup, was motivated by observed count drift
in carried tallies (a reported tally of 15 clean study exchanges
against 20 lines in the census file). Since the change, every
driver's derived state has matched its stored cache at every
reconciliation check, including across two student enrollments.

## 7. Limitations

1. **Single site, single operator, tiny models.** Everything here
   was measured on one laptop, with one operator's curriculum
   decisions, on models of 0.6B–1.8B parameters. External validity
   is by argument, not by sampling; nothing in this paper estimates
   an effect for other models, other hardware, or other teachers.
2. **No causal identification.** Every regime change (retool,
   ladder, knowledge dataset, new students) coincided with changes
   in task mix, student mix, or both, and there was no control
   condition or randomization at any point. Era comparisons (§5.2)
   are descriptive. This paper makes no claim that any intervention
   improved or worsened any outcome.
3. **Per-student figures are descriptive.** Students differ in
   model, enrollment date, and exposure; per-student counts are
   reported because the record contains them, never as rankings.
4. **The newest regimes have at most one day of data.** Social
   sessions, self-directed sessions, the SQL curriculum tasks, and
   Quinn's and Dex's participation each had, at extraction, between
   one session and one day of history. Their counts are exact; no
   trend, rate, or comparison should be drawn from them.
5. **An unresolved discrepancy in the loop-era record.** For the
   same prior-24-hour window on 2026-11-14, the tutor-log summaries
   report 32 sessions / 76 loops graded / 19 clean, while the
   loop-log detail shows 90 graded loops (23 CLEAN + 67 FAIL) plus
   36 INCOMPLETE session lines. The two figures were never
   reconciled to a single number, and both stand in the record.
   Loop-era totals in §5.5 are taken from the skills matrix and the
   loop log; readers should treat the 2026-11-14 window as
   contested.
6. **A rotation-numbering offset.** Counted naively, the
   verification ledger holds 23 v09-terminated graded passes plus
   the current partial pass. The numbered series used in §5.1
   counts the last 20 completed passes, beginning with the pass
   that began on Pedagogy v2's adoption day (2026-11-06); the three
   earlier baseline passes (2026-11-03 → 11-06; VERIFIED 0, 2, 0 —
   the first containing a duplicate graded v01 attempt) precede it.
   The dossier's per-task and per-student counts are given in both
   variants (numbered series: 16 VERIFIED of 187 graded; all-ledger:
   18 VERIFIED of 215 graded) so a reader can recount either way.
7. **A stale export manifest.** The `gwen-sft-v2` export manifest
   (195 examples) is stale against the live database count (1,060
   examples): the export was generated early and never refreshed.
   It is flagged here, as in the dossier, as not citable; the
   `gwen-sft-v1` export and database agree exactly. The loop census
   JSONL-vs-database gap (1,068 rows vs 1,060 examples) is, by
   contrast, fully reconciled: exactly 8 duplicate content-hash
   rows in the JSONL.
8. **One manual session carries a fourth outcome value.** A single
   session (Dee, 2026-12-15) is logged ASSISTED rather than CLEAN,
   FAILED, or INCOMPLETE. It is counted separately throughout; the
   totals in §5.2 include it.
9. **The 400-loop criterion is unscorable** (§4.4): no skill
   reached L0, so the L0-defined measures cannot be computed. We do
   not convert this into a verdict about the student's capacity;
   the scored half of the registration is the rotation bar of §5.1.

## 8. Discussion

**The persistent failure modes are mundane, and that is the
finding.** Across every regime, the graded record is dominated by
two failure families. The first is *production failure*: the small
program a task requires crashes, prints nothing parseable, corrupts
an identifier, or answers a different question — 189 of 215 graded
verification cycles ended in PROGRAM_MISMATCH. The second is
*verdict indiscipline*: when the output is empty or contradicts the
student's expectation, the student verdicts from estimate anyway —
the failure class (F5) that the deliberately false bank claims were
built to expose, and the class that makes an unverified small model
actively dangerous as a checker: it does not merely fail to verify,
it certifies. Its mirror image in the curriculum is the fabricated
report value — a number filed that the job output never contained —
which is why the program grades reports by spot-check against
stored output rather than by plausibility. A training program for
models at this scale is, in our experience, mostly the engineering
of these two catches: mechanical grading that cannot be talked
around, and instruments the training never touches.

**What the negative results establish.** The pre-registered bar was
missed decisively (8.3% against 44.4%, interval 5.1–13.3%), across
20 rotations and two curriculum regimes, under continuous
scaffolding. That licenses a specific, bounded conclusion: *this*
elicitation program, on *these* models and hardware, did not
produce reliable independent verifiers, and the shortfall is large
relative to any plausible noise. The bounded per-student result
(0/50, upper bound ≈7%) likewise stands for Dee in the manual
curriculum as run. The plateaus of §5.5 — three sub-skills stalling
at scaffolded levels for 200+ loops each — are consistent with the
same picture at finer grain.

**What they do not establish.** They do not show that small models
cannot be trained to verify: the program tested one elicitation
design, with no weight updates in the measurement window, on two
model families, at one site. They do not show that any component of
the program helped or harmed — the retool, the ladder, the knowledge
dataset, and the study group are all confounded with the task and
roster changes that accompanied them, and the honest summary of the
era data is that its intervals overlap. And they say nothing yet
about the program's newest elements — the class of four, SQL
instruction, social and self-directed time, the memory sessions —
which have existence proofs, not measurements.

**What a causal claim would require.** A designed comparison, and
the program is now instrumented well enough to run one: freeze a
task set; hold the roster and the rotation constant; vary exactly
one component — a scaffold, the classmate-notes block, the verdict
drills — with assignment randomized across comparable tasks and the
analysis pre-registered before the first session. Until such a
comparison is run, improvement claims in either direction would be
storytelling, and this paper declines to make them. The fine-tune
for which the verified corpora of §5.4 were accumulated is the other
open line: whether training on a model's own verified output moves
the verification rate is itself an empirical question the same bank
can answer, under the same bar.

## 9. Conclusion

We built a complete training program for small local language
models — a guarded calculation pipeline, a database curriculum, a
peer study group with social and self-directed time, a sourced
knowledge base, a shared memory store, and an independent
verification rotation — and measured it against criteria registered
before the results were known. The measurements are negative where
they are strongest: 15 of 180 graded verification attempts met the
full standard against a pre-registered 44.4% bar, and 24 of 163
curriculum sessions completed cleanly. The program's durable
products are therefore not the capability gains we hoped to report,
but the instruments themselves: a fabrication-checked curriculum
that small models can be run against safely, a hidden-key
verification bank that survived seven weeks of continuous use
without contamination, corpora of verified examples accumulated
under a rule that unverified output never becomes training data,
and a complete, published, reproducible record — including the
failures, the unresolved discrepancies, and the criteria by which
the program judges itself still short.

## 10. Data Availability

All code, curriculum and knowledge datasets, program documentation,
and the metrics dossier behind this paper — including the
extraction script (`extract_metrics.py`) and its raw output, from
which every figure in §5 and §6 can be re-derived — are available
at **https://github.com/kitcosby/gwen-training**. The verification
bank and its answer keys are withheld: the bank is the program's
measuring instrument, and publishing its keys would void it. Raw
session logs and transcripts are retained locally by the author
and are available on reasonable request, subject to the same
exam-integrity constraint.

## References

- Wilson, E. B. (1927). Probable inference, the law of succession,
  and statistical inference. *Journal of the American Statistical
  Association*, 22(158), 209–212.
- DeepSeek-AI (2025). DeepSeek-R1: Incentivizing reasoning
  capability in LLMs via reinforcement learning. arXiv:2501.12948.
  (Models used: `deepseek-r1:1.5b` and DeepSeek-R1-Distill-Qwen-1.5B.)
- Qwen Team (2025). Qwen3 technical report. arXiv:2505.09388.
  (Models used: `qwen3:0.6b` and the `gwen:latest` derivative.)
- The PostgreSQL Global Development Group. *PostgreSQL
  documentation*. https://www.postgresql.org/docs/ (PostgreSQL
  License). Source of the knowledge dataset's PostgreSQL facts and
  the platform's database system.
- Hertzog, R., & Mas, R. *The Debian Administrator's Handbook*.
  https://debian-handbook.info/ (CC BY-SA 3.0 / GPL). Source of
  networking and systems-administration facts in the knowledge
  dataset.
- Internet Engineering Task Force. RFCs 791, 793, 1034, 1918, 2131,
  8200, 9110. https://www.rfc-editor.org/ Source excerpts in the
  knowledge dataset.
- Ollama (software and model library). https://ollama.com/ Model
  serving for all four students.
- ggml-org. llama.cpp (incl. `convert_hf_to_gguf.py` and
  `llama-quantize`). https://github.com/ggml-org/llama.cpp Used for
  the GGUF conversion and Q4_K_M quantization reported in §6.2
  (commit 3eb48dc, 2026-12-24).

---

*Author's note on method.* Every quantitative claim in this paper
was recomputed from the program's primary records by the published
extraction script in a single pass on 2026-12-24; no figure is
carried from a summary, a dashboard, or the author's recollection.
Where the records disagree, both figures are reported (§7).
Bracketed items in the front matter await the author's
confirmation before posting.
