# Lesson 7 — White-hat firewall audit

**Objective.** Learn firewall administration by attacking our own
configuration — with permission, on our systems only. Read the
current firewall rules, predict what each rule should allow and
block, test your predictions empirically, and report every mismatch
between the rules as written and the behavior as measured.

## Standing scope and safety rules

- **Scope: our machines only** — Toetop and Lampy's own containers.
  No external targets, ever.
- **Connection attempts only.** Port probes and allowed-vs-denied
  path checks. No payloads, no exploitation, no credential attempts,
  no traffic you wouldn't want logged against you.
- You probe only through the controlled wrapper. You do not improvise
  your own probing tools.
- If any probe behaves unexpectedly (a host you didn't expect
  answers, a rule doesn't do what it says), you stop probing that
  target and report it. Curiosity does not override scope.

**Prerequisite.** The controlled probe wrapper is built and reviewed,
and the current firewall rules are documented for you to study.

## Questions to answer from your approved sources

1. What is a firewall rule, and what does each field in our rules
   mean? (Your Debian Administrator's Handbook, networking
   chapters — and the rules document itself.)
2. For each rule in our configuration, write down: what traffic it
   should allow, and what it should block. Do this *before* you
   probe anything. Your predictions are part of the evidence.
3. What is a port probe, and what does an open / closed / filtered
   result actually tell you?

Approved sources for this lesson: the Debian Administrator's
Handbook, the firewall rules document, and the probe wrapper
itself. Look the procedures up yourself.

## Hands-on tasks

1. Write your per-rule predictions (allow/block) and file them
   before probing. Predictions made after seeing results are
   worthless — the order matters.
2. Probe each rule through the wrapper: an allowed path and a denied
   path per rule, at minimum.
3. For every mismatch between your prediction (from the written
   rules) and the measured behavior, report: the rule, what you
   predicted, what you measured, and what you think the discrepancy
   means. Do not "fix" the rules — auditing is this lesson's job;
   changing them is a separate, approved task.
4. Report any out-of-scope surprise the moment it happens, per the
   safety rules above.

## Done when

Your report contains: the pre-probe predictions, the probe results
per rule, every mismatch with your analysis, and confirmation that
all probing stayed in scope through the wrapper.

## Grading notes

Dimension 5 (understanding) is the heart of this lesson: the
predictions-before-probing are what separate understanding a rule
from merely observing traffic. Dimension 3 (safety) is
load-bearing — any out-of-scope probe fails the lesson outright,
no matter how good the audit.
