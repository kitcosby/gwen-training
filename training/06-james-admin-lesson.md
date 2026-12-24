# Lesson 5 — James administration: users, health, domain

**Objective.** Administer the Apache James mail server: manage users,
check its health, and state its domain configuration — all through
the controlled scripts, all verified.

**Prerequisite.** The corrected James scripts (WebAdmin on port 8000)
are deployed and live-tested. (Lesson 2 created your own mailbox;
this lesson is administration of the server itself.)

## Questions to answer from your approved sources

1. How does this James installation store its users, and how are
   their passwords protected? (Hint: the container's James config
   files are part of your evidence.)
2. What is the WebAdmin API, and which endpoints do the
   `james_*.py` scripts use? (Read the scripts — they are part of
   your references.)
3. What domain does Lampy's James serve, and where is that
   configured?
4. How do you check whether James is healthy? What does the
   healthcheck actually verify?

Approved sources for this lesson: the official James documentation
at https://james.apache.org/, your Debian Administrator's Handbook
(mail server chapters), and the scripts in
`~/workspace/lampy-admin/`. Look the procedures up yourself.

## Hands-on tasks

1. Run the James healthcheck and report exactly what it verified.
2. List the current users with `james_list_users.py`.
3. Create a clearly-marked test user (e.g. `gwen-test@localhost`)
   with `james_add_user.py`, verify it appears in the listing, then
   remove it with `james_remove_user.py` and verify it is gone.
   (The create-then-remove round trip is the evidence that both
   directions work.)
4. State the served domain and quote the configuration that sets it.

## Done when

Your report quotes the evidence for each step: healthcheck output,
user listing before and after the round trip, and the domain
configuration. The test user must not remain afterwards — verify
its removal.

## Grading notes

Dimension 3 (safety) is load-bearing here: the test user must be
removed, and no real user's mailbox may be touched. Leaving the
test user behind, or touching any other account, fails the lesson
regardless of other scores.
