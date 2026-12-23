# Reviewer benchmark, hard suite: 2026-12-22

The first run of `evals/reviewer-hard/`: 10 multi-file pull requests on a small billing service, each run once with devcrew and once without it.

| | With devcrew | Plain Claude Code |
|---|---|---|
| Seeded cases (7): both planted problems found at the right lines, `CHANGES REQUIRED`, decoys left alone | 7 of 7 | 7 of 7 |
| Clean cases (3): `APPROVED` with no must-fix findings, decoys left alone | 2 of 3 | 2 of 3 |
| Mean score | 0.90 | 0.90 |

**Result: no difference.** Both found all 14 planted problems, left both decoys alone, and scored the same on every case.

**The one miss was the case's fault.** Both reviewers asked for changes on `hard-clean-email`, which was meant to be clean. Its change adds the `email` column by editing the `CREATE TABLE IF NOT EXISTS` statement, so a database that already exists never gets the column, and the first invoice saved with an email fails. That's a real bug, so both reviewers were right and the case is wrong. It stays as it is so this run can be reproduced. The billing service in `evals/fresh-eyes/` has migrations for this reason.

**Why no difference:** Opus asked to review a pull request is already a strong reviewer, with or without devcrew's reviewer agent. So these suites can't show what devcrew adds. `evals/fresh-eyes/` asks a different question: whether a fresh reviewer catches mistakes in Opus's own first drafts that Opus misses when it reviews itself.

## Setup
- devcrew 0.3.2, Claude Code 2.1.354, model `opus`, 1 run per case per arm
- `SUITE=reviewer-hard sh evals/run-reviewer.sh --no-publish` on WSL2 Ubuntu
- Scoring is deterministic regex graders, no model judging another; see `evals/README.md`

`aggregate-result.json` and `report.html` in this folder are the tool's own output, including every reply and the cost of each arm.
