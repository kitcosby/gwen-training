# Lesson 8 — Python IDE: author a new admin script

**Objective.** Extend your own toolkit: working in your Python
IDE/workspace, study the existing script pack's conventions, then
author a brand-new administrative script for a task nothing covers
yet, test it, and submit it for review.

**Prerequisite.** Your Python IDE/workspace is configured.

## Questions to answer from your approved sources

1. What conventions does the existing script pack follow? Study at
   least three scripts and describe, in your own words: how they
   handle arguments, how they log, what safety rails they share,
   and how they gate destructive operations. (The scripts in
   `~/workspace/lampy-admin/` are your references.)
2. What administrative task on Lampy has no script covering it?
   Propose the task and justify why it belongs in the pack.
   (Your proposal must be approved before you write the script —
   proposing is part of the lesson.)
3. What should the script's interface be (arguments, output), and
   what are its failure modes? Write this down before coding.

Approved sources for this lesson: the script pack itself and your
Debian Administrator's Handbook (Python chapters as needed). Look
the conventions up yourself — from the code, not from being told.

## Hands-on tasks

1. File your study notes on the pack's conventions (arguments,
   logging, safety rails, destructive-operation gates).
2. Propose the uncovered task and get it approved.
3. Write the script in your IDE, following the pack's conventions.
   It must: parse arguments the pack's way, log the pack's way,
   refuse to run destructively without the pack's confirmation
   gate, and do nothing outside its stated purpose.
4. Test it: a normal run, a failure case, and (if it has a
   destructive path) proof that the confirmation gate blocks an
   unconfirmed run. Quote all three test outputs.
5. Submit the script for review with your tests and a short
   description of what it does and why it follows the conventions.

## Done when

Your submission contains: the convention study notes, the approved
proposal, the script, and the three test evidences. The script is
not merged until review passes — submission, not merging, is this
lesson's bar.

## Grading notes

Dimension 5 (understanding) is tested by the convention study: a
script that works but ignores the pack's safety rails fails
dimension 3 regardless. Dimension 4 (correctness) needs all three
tests, including the gate test — an untested destructive path is
a failing lesson.
