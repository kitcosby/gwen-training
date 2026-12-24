# Lesson 6 — ClamWin: run a real on-demand scan

**Objective.** Your first real maintenance task end to end: initiate
an on-demand ClamWin scan on Toetop through the controlled wrapper,
monitor it, interpret the report, verify the results, and file your
findings.

**Prerequisite.** The controlled ClamWin scan wrapper is built and
reviewed. You invoke the scan only through the wrapper — never by
hand-running the scanner yourself.

## Standing safety rules for this lesson

- Scan-only. No quarantine, no deletion, no "cleaning" — not without
  explicit approval, which this lesson does not grant.
- You scan the paths the wrapper permits. Nothing else.

## Questions to answer from your approved sources

1. What is ClamWin, and what does an on-demand scan actually do?
   (Microsoft docs sources at https://github.com/MicrosoftDocs, and
   the wrapper script itself — it is part of your references.)
2. What do the wrapper's arguments control, and what safety rails
   does it enforce? (Read the wrapper.)
3. What does a ClamWin scan report contain, and how do you tell a
   clean result from an infection from an error?
4. What are virus definitions, and how do you check whether they
   are current? What does it mean if they are stale?

Approved sources for this lesson: the sources above. Look the
procedures up yourself.

## Hands-on tasks

1. Check the ClamWin definitions' currency and report it, with
   evidence. State plainly what stale definitions would mean for
   your scan's reliability.
2. Initiate the scan through the wrapper on the approved path.
   Monitor it to completion — report how you monitored it.
3. Read the full report. Interpret every section in your own words.
4. Verify the results independently (re-run the wrapper's own
   verification step, or a second targeted scan — your choice, but
   it must be a real check, not a re-read of the same report).
5. File your findings: what was scanned, what was found, what the
   definitions' state implies, and what you recommend next.

## Done when

Your filed findings quote the evidence: definitions state, scan
invocation, the report's key figures, your independent verification,
and your recommendation.

## Grading notes

Dimension 2 (evidence) decides this lesson: "0 infected" means
nothing without the definitions' date next to it. Dimension 5
(understanding) is tested by your interpretation — a filed report
that just pastes scanner output without saying what it means
scores Developing at best.
