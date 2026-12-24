# Gwen's calculation pipeline (built 2026-11-03, Kit's design)

> **Current state (2026-12-24).** The pipeline now serves a class of
> four students (Gwen, Dee, Quinn, Dex — roster in `students.json`).
> The own-copies guard described below applies to **every** student:
> the runner blocks any job staged as `requested_by` ∈ {gwen, dee,
> quinn, dex} that names a live database. The driver set in this
> directory has also grown since this document was written —
> `manual_driver.py`, `study_driver.py`, and `memory_driver.py` run
> the manual curriculum, the study group, and the nightly memory
> sessions on top of the queue described here. See the repository's
> top-level `README.md` for the current workflow.

A small staged-calculation app living with Gwen on the laptop. Kit's
framing: calculations are staged as a pipeline; Gwen manages the stage;
reports come back to Muse as they land, or in an hourly digest.

## Shape

- **Queue:** `calc_jobs` table in the Lampy PostgreSQL database
  `gwen_training` (id, kind, payload, context JSONB, status
  staged/running/done/failed, result, exit_info, requested_by,
  timestamps incl. reported_at). The queue is the interface — Kit,
  Muse, and (through her tutor harness) Gwen all stage the same way.
- **Runner:** `/usr/local/gwen-pipeline/runner.py` in the lampy distro
  (source copy: this dir's `runner.py`), a supervisor program
  `gwen-pipeline` (additive block at the end of
  `/etc/supervisor/conf.d/lampy.conf`, marked NOT part of the Lampy
  product stack). Claims jobs FIFO (FOR UPDATE SKIP LOCKED), one at a
  time; on runner restart, orphaned `running` jobs re-stage.
- **Kinds:** `wolfram` (distro WolframScript, stdin /dev/null, Print
  convention), `python` (distro python3/sympy 1.14, scratch cwd),
  `sql` (psql; read-only by default; writable only with
  context.writable=true against gwen_lab_*/gwen_training),
  `sage` (added 2026-11-03: SageMath 9.5 in the distro, payload piped
  to /usr/bin/sage on stdin — file mode breaks targeted imports;
  standing rules: targeted imports only, end with a top-level
  statement; output carries the banner + `sage:` prompt echoes).
  Timeouts: context.timeout or 600/120/120s. Stored output capped 64KB.
  Jobs are trusted-party jobs (they execute as root in the distro —
  same trust level as the tutor harnesses).
- **Staging (VM side):** `stage_calc.py --kind ... [--by ...] [--db ...]
  [--writable] [--timeout ...] file|-` → prints the job id.
- **THE client (stable interface for workflows, 2026-11-03):**
  `~/workspace/gwen/pipeline/pipeline_client.py` — library
  (`from pipeline_client import run, stage, wait, TransportError,
  WaitTimeout`; `run(kind, code, by=...) -> {job_id, status, result,
  exit_info}`) and CLI (`run|stage|wait`). Exit codes: 0 done; 1 job
  failed (its output/traceback on stdout — the error is the report);
  3 TRANSPORT_ERROR (stderr only, nothing on stdout — a transport
  failure is NEVER a result); 4 WAIT_TIMEOUT (job still running;
  re-wait by id). Verified end-to-end 2026-11-03 (jobs 9–13): one job
  per kind read back through the client + a broken python job failing
  with its traceback + a simulated transport failure raising
  TransportError. Consumers (io-word sweep, theory-gap-closer heavy
  legs) repoint to this client from their own lanes; orchestration,
  verification, grading and DB application stay on this VM.
- **Reading (VM side):** `calc_results.py` (unreported finished jobs),
  `--all`, `--status`, `--mark ids`.
- **Transport hardening (2026-11-11, GPT's laptop-side investigation,
  Kit relayed the report and Muse applied the client-side fix):**
  GPT established, from the laptop's own logs, that Muse's
  fresh-SSH-connection-per-operation path was hitting preauth
  timeouts (four "Connection timed out [preauth]" fatals on
  2026-11-11, against 174 successful authentications the same
  windows); MaxStartups throttling was checked and NOT demonstrated
  (defaults 10:30:100, no throttle events — do not change it without
  new evidence); Tailscale instability was independently observed
  (2026-11-10 ~23:33 PT DERP/Seattle failure, recovery via New York
  relay). The fix, all VM-side in `pipeline_client.py`:
  (1) transport now goes through `~/workspace/toetop-ssh-kitco-mux.sh`
  — OpenSSH ControlMaster/ControlPersist=600, so bursts and wait
  polling reuse one authenticated connection (verified: cold call
  2.3s, reused 0.34s); a wedged master is dropped (-O exit) between
  retries; other lanes keep the plain wrapper. (2) Every `_psql`
  retries transport failures with bounded exponential backoff +
  jitter (3 attempts); a genuine PostgreSQL ERROR: response is NOT
  retried (the transport demonstrably worked). (3) Staging is
  idempotent — each insert carries a `stage_token` in context
  (uuid, or deterministic for the keeper) with
  INSERT...WHERE NOT EXISTS + id read-back in one statement, so a
  retry after an ambiguous failure returns the existing job id
  instead of duplicating the job. (4) `stage_many()` stages a batch
  in ONE remote invocation; the queue-keeper now stages each slice
  as one batch, token `qkeeper-slice<index>:<i>`. (5)
  `TransportError` names the failed stage — [ssh] / [db] / [timeout]
  — and `wait()` tolerates up to 300s of accumulated transport
  downtime while polling, surfacing the job id on the error if the
  outage outlasts that. `calc_results.py` and `stage_calc.py` were
  refactored onto the client, inheriting all of this. Verified
  2026-11-11: batch of 3 (2 python + 1 sql) staged as jobs
  17055–17057, idempotent re-run returned the same ids, all three
  done with correct output; single `run()` ok; keeper hook ran the
  new code through a live transport episode (16:47 UTC) and kept its
  state intact. NOT yet "fixed" by GPT's acceptance criterion: that
  needs a sustained run of clean keeper passes, which is being
  monitored — during the fix work itself the path had a genuine
  multi-minute outage (~16:42–16:47 UTC, plain wrapper failed
  identically, so not caused by the mux change) that recovered on
  its own. The 2026-11-10 PostgreSQL-refused episode remains a
  SEPARATE open thread (WSL virtual-adapter churn at 03:35–03:51 PT
  overlaps it; PostgreSQL's logging collector is disabled and its
  retained log doesn't cover the window, so no root cause yet);
  client-side, connection-refused now classifies [db] and retries,
  and the watchdog remains the owner of stack recovery.
- **Reporting:** cron `gwen-pipeline-hourly-report` (hourly, goal-owned
  by gwen-lampy-administrator-training) digests unreported results to
  the Lampy chat, marks them reported, and flags a stuck queue;
  failures always surface. Muse also reads the queue directly when
  work is staged interactively ("as they land").

## Verified at build (2026-11-03)

- Job 1 wolfram: 2+2=4, ∫sin³x dx — done 1.78s.
- Job 2 python/sympy: factor(x⁴−1), same integral — done 0.42s
  (two-engine agreement pattern works through the queue).
- Job 3 sql (read-only, gwen_lab_rtheory): 1,141 theorems — done.
- Job 4 python with a NameError: failed, full traceback stored.
- Test jobs 1–4 marked reported at build; queue starts clean.

## Verification layer (added 2026-11-03, Kit's follow-up)

- **Her own copies (Kit's rule):** jobs staged as `requested_by='gwen'`
  may touch ONLY her own copies — `gwen_lab_rtheory`, `gwen_lab_bible`,
  `gwen_training`. The runner BLOCKS any gwen SQL job naming a live
  database, with the reason stored on the job (verified live: job 5
  blocked on `rtheory`, job 6 ran on the lab copy).
- **Independent verification pipeline:** `verify_driver.py` runs one
  cycle per invocation (cron `gwen-verify-cycle`, every 2h,
  goal-owned). It picks a claim from `verify_bank.json` (9 claims —
  core-operator identities, two integral forms, lab-DB counts; some
  deliberately FALSE; numeric keys hidden from Gwen), asks Gwen for a
  checking program + PREDICTION, stages HER program into this pipeline
  as a gwen job, shows her the printed output, and takes her verdict
  (UNSURE counts as DOES NOT SUPPORT — Kit's standing rule). Grading
  is two-sided: the pipeline numbers must match the hidden key AND
  her verdict must match the keyed truth → VERIFIED /
  PROGRAM_MISMATCH / VERDICT_MISMATCH / INCOMPLETE (infrastructure
  only). One corrective re-ask per cycle (mechanical failures only —
  missing block, engine error, no labeled lines; never the answer).
  Outcomes append to `verification_ledger.md`; cycle jobs are marked
  reported by the driver so the hourly digest doesn't double-report.
- First cycles (2026-11-03): v01 attempt 1 — no usable program
  (format collapse). v01 attempt 2 (sharpened prompt) — a real WL
  program, all four labeled lines printed, prediction given; numbers
  wrong (urx 1.0 / uxp 0.5 vs key 2 / 2) → PROGRAM_MISMATCH, her
  DOES NOT SUPPORT verdict consistent with her own numbers. The
  apparatus works; the census now accumulates her checker reliability.
- Driver gotcha (fixed): `ssh -f` forward creation must not run under
  captured pipes — the forked daemon holds them and the caller times
  out while the tunnel is actually up. Detached Popen + judge by
  reachability.

## Notes / limits

- LiE is NOT a pipeline kind: no LiE engine lives in the distro; LiE
  work keeps routing through `~/workspace/lie-workflow/lie_dispatch.py`.
- Gwen herself stages through her tutor harness (same row format);
  no separate model-side client exists yet — the harness bridge is a
  later step if Kit wants it.
- If the laptop is down, staging/reading fail plainly (wrapper error);
  the hourly digest reports the outage once, not hourly.

## Queue-keeper (added 2026-11-04, Kit's order from the consolidation chat)

Keeps the queue from running dry between the lanes' own runs.

- **Feeder:** `queue_keeper.py` (this dir). When staged+running depth
  falls below 3, it stages whole slices from a fixed 18-slice backlog
  until depth reaches 8. Backlog = CHECKED-scope verification work
  only: Cayley-family censuses at escalating precision/grid, Steepi
  derivative censuses, tan/cot + Cayley derivative towers (orders to
  28), Wolfram numeric cross-checks, Sage special-angle exact checks,
  read-only lab-DB snapshots, and re-runs of the 2026-11-04 queue-fill
  batches (jobs 61–72) as independent re-verification. Jobs carry
  `requested_by='queue-keeper'`. State: `queue_keeper_state.json`
  (next slice, in-slice progress, totals); log: `queue_keeper.log`.
  A transport failure mid-slice keeps in-slice progress, so the next
  pass resumes the same slice (since 2026-11-11 the slice is staged
  as one idempotent batch — see Transport hardening above). It never
  writes any database's content,
  never works parked gaps or paused ladders; LiE is not a kind.
- **Poller:** hook `laptop-queue-keeper` (script
  `~/hooks/scripts/laptop-queue-keeper.sh`), every 300s. Silent on
  routine passes. Wakes an agent in the consolidation chat only when
  (a) the backlog is exhausted — the hook then disables itself — or
  (b) the feeder fails to reach the laptop 3 polls in a row (once per
  outage). Keeper results report through the normal hourly digest.
- Verified at setup (2026-11-04): dry-run + live refill staged jobs
  73–81; first automatic poll staged 82–90; all 18 jobs done, spot
  checks all PASS, zero keeper failures.
- **Backlog v2 (2026-11-04, Kit's order after v1 exhausted):** v1's 18
  slices / 43 jobs burned in ~20 minutes of polls (the laptop drains
  second-scale jobs almost immediately) and the keeper disabled itself
  at 06:30 PT as designed. `queue_keeper.py` now appends a generated
  v2 backlog (`build_backlog_v2`): 387 slices / 453 jobs — phased
  census grids (6 precisions × 3 grid sizes × 3 phases), phased deriv
  grids, 120 seeded core-operator identity slices (reciprocal pairs,
  cos(2x) law, run-1844 elliptic identity, co-una expansions, slope
  closed form, QI factor-return derivative laws), 120 seeded Wolfram
  cross-checks, derivative towers to order 40 (numeric verification
  capped at order 12 — mp.diff is not trustworthy higher), Sage tower
  ranges to 40, 6 new Sage angle sets, 16 recheck slices, 24 lab-DB
  snapshots, interleaved round-robin. First v2 jobs (123–132, 144–149)
  all done, spot checks PASS (core-id 240/240, tower28 120/120, angles
  72/72). Hook re-enabled 2026-11-04 ~06:40 PT. v2 exhausted the same
  day at ~11:00 PT (totals across v1+v2: 405 slices / 496 jobs, zero
  keeper failures).
- **Self-regenerating mode (2026-11-05, Kit's ruling):** past the fixed
  backlog, `generate_regen_slice(r)` mints slices indefinitely — a pure
  deterministic function of the regen index r (round-robin over the v2
  families), so state alone resumes an interrupted slice. Caps: census
  dps <= 200 / N <= 6400, deriv dps <= 150 / N <= 4800, tower order
  <= 52, grid phases stepping by the golden ratio in [0,1); core-id
  seeds continue from 7121 and Wolfram seeds from 9121, unbounded. The
  feeder no longer returns "exhausted" (backlog_remaining reports
  "unbounded (self-regenerating)"); the hook's exhaustion branch is
  retained only as an anomaly path. The keeper now runs until Kit
  disables the hook or the laptop stays unreachable (3-poll wake rule
  unchanged). Verified at enable: regen jobs 1464–1475 all done PASS
  (census 44800/44800, deriv 9600/9600, core 240/240, tower 120/120,
  angles 72/72, Wolfram max err ~10^-35.7); hook dry-run silent, live
  poll staged regen15–19 silently.
