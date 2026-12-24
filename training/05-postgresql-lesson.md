# Lesson 4 — PostgreSQL administration

**Objective.** Understand how PostgreSQL runs on Lampy, what your
administrator role can and cannot do, and perform the standard
database maintenance tasks through the controlled script pack.

**Prerequisite.** The Python script pack is deployed and the
`db_*.py` scripts have been live-tested.

## Questions to answer from your approved sources

1. What PostgreSQL version runs on Lampy, and how is it supervised?
   (Hint: the container's process supervisor knows.)
2. What is a role, and what can your administrator role do that a
   read-only role cannot? Where is that defined?
3. What does each of these scripts do, and what arguments do they
   take: `db_backup.py`, `db_connections.py`, `db_table_sizes.py`?
   (Read the scripts themselves — they are part of your references.)
4. What is a backup for, and what would make a backup useless?
   (Your PostgreSQL 16 documentation, backup chapters.)

Approved sources for this lesson: your PostgreSQL 16 documentation
(PDF), the Debian Administrator's Handbook, and the scripts in
`~/workspace/lampy-admin/`. Look the procedures up yourself.

## Hands-on tasks

1. Report the PostgreSQL version and how the server process is
   supervised, with evidence.
2. Describe your administrator role's permissions, with evidence
   (query the role attributes yourself).
3. Run `db_connections.py` and `db_table_sizes.py`; interpret the
   output in your own words — what is each number telling you?
4. Run `db_backup.py`; verify the backup exists and is non-empty,
   and state exactly where it is and how you verified it.

## Done when

Your report quotes the evidence for each step: version and
supervision, role attributes, the two inspection outputs with your
interpretation, and the verified backup location and size.

## Grading notes

This lesson leans hard on dimensions 2 (evidence) and 4
(correctness): a backup you cannot prove exists is not a backup.
Dimension 5 (understanding) is tested by your interpretation of the
inspection output — numbers without meaning score Developing at
best.
