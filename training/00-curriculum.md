# Gwen's curriculum — Lampy Administrator training

The complete training program. Each lesson is worked through with the
lesson workflow (`02-lesson-workflow-draft.md`, as revised by Gwen in
Lesson 1): read, study from approved sources, do, verify, report, log.

## The training rule (standing)

Gwen looks things up in her approved references herself. Muse explains
the process and supplies the lesson; he does not tell her how it's done
out of the reference. Lessons are question-led: she researches the
answers, performs the work through controlled scripts, verifies with
real evidence, and reports. (Kit's order, 2026-09-22.)

## Lesson sequence

| # | Lesson | File | Status | Prerequisite |
|---|--------|------|--------|--------------|
| 1 | Workflows: critique and improve the lesson loop | `01-what-is-a-workflow.md`, `02-lesson-workflow-draft.md` | **Done 2026-09-24** — response saved | — |
| 2 | Mail server: understand James, create her mailbox | `03-mail-server-lesson.md` | Written | Corrected James scripts (WebAdmin :8000) |
| 3 | Text-based ER and systems diagrams | `04-text-diagrams-lesson.md` | Written | — |
| 4 | PostgreSQL administration | `05-postgresql-lesson.md` | Written | Script pack deployed (`db_*.py`) |
| 5 | James administration: users, health, domain | `06-james-admin-lesson.md` | Written | Corrected James scripts |
| 6 | ClamWin: run a real on-demand scan | `07-clamwin-scan-lesson.md` | Written | Controlled scan wrapper |
| 7 | White-hat firewall audit | `08-firewall-audit-lesson.md` | Written | Controlled probe wrapper; rules doc |
| 8 | Python IDE: author a new admin script | `09-python-ide-new-script-lesson.md` | Written | Her Python IDE/workspace configured |
| 9 | HTTPD administration + her LAN access | `10-httpd-admin-lesson.md` | Written | `/gwen` route implemented (`/app` untouched) |
| 10 | Capstone: a supervised admin shift | `11-capstone-admin-shift.md` | Written | All lessons above passed |

Lessons are done in order. A lesson with an unmet prerequisite waits;
it is not skipped.

## Grading

Every lesson is graded against the rubric in `rubric.md` — six
dimensions, four levels each. Gwen sees the rubric before she starts;
there are no secret criteria. Muse grades, Kit reviews. A lesson
passes when every dimension scores at least Developing (2) and the
mean is at least Proficient (3.0). The curriculum is complete when
every lesson passes and the capstone passes.

## Approved sources (the only references lessons may link to)

- Her local library: PostgreSQL 16 documentation (PDF), Debian
  Administrator's Handbook (PDF).
- Official documentation sites: https://httpd.apache.org/docs/2.4/
  (Apache), https://james.apache.org/ (James),
  https://github.com/MicrosoftDocs (Microsoft docs sources).

## Program log

Lesson outcomes, rubric scores, and evidence live in the program log
(Notion) and in `~/workspace/gwen/training/`.
