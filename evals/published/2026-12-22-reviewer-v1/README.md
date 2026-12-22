# Reviewer benchmark v1: 2026-12-22

The first full run of `evals/reviewer/`: 15 small pull requests, each run once with devcrew and once without it.

| | With devcrew | Plain Claude Code |
|---|---|---|
| Seeded cases (11): planted problem found at the right line, `CHANGES REQUIRED` | 11 of 11 | 11 of 11 |
| Clean cases (4): `APPROVED` with no must-fix findings | 4 of 4 | 4 of 4 |
| Mean score | 1.00 | 1.00 |
| Cost (list-price estimate) | $3.23 | $2.06 |

**Result: no difference.** Both caught every planted problem and approved every clean change. devcrew's reviewer agent ran in all 15 cases and cost 57% more.

**Why:** the cases are too easy to tell the two apart. Each is one short file with one problem in a diff of about 20 lines, and the request states the task and its acceptance check. Opus finds the one problem in 20 lines with or without devcrew. These cases stay as a quick smoke test; `evals/reviewer-hard/` is the comparison that matters.

## Setup
- devcrew 0.3.1, Claude Code 2.1.354, model `opus`, 1 run per case per arm
- `sh evals/run-reviewer.sh --no-publish` on WSL2 Ubuntu, 529 seconds
- Scoring is deterministic regex graders, no model judging another; see `evals/README.md`

`aggregate-result.json` and `report.html` in this folder are the tool's own output, including every reply.
