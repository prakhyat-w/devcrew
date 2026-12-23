# Fresh eyes

Does a second pair of eyes catch mistakes that the author misses, even when the author is Opus?

The [reviewer suites](../README.md) ask a different question: can a reviewer find problems that someone planted? Opus finds them with or without devcrew, so those suites can't tell the two apart. This experiment plants nothing. Opus writes real changes from a task description, and hidden tests check what it wrote.

## What runs

There are 8 tasks, all changes to the same small billing service. Its `CLAUDE.md` sets conventions: money in integer cents, SQL only in `repo.py`, time from `clock.now()`, schema changes as migrations, no new dependencies, and tests for every change. Each task names its exact interface (function names, routes and response shapes) so hidden tests can check it. The tasks have the kind of edge cases that are easy to miss:

| Task | Easy to miss |
|---|---|
| `late-fees` | the 29/30-day boundary, a fee on the unpaid part only, rounding down to a cent |
| `statement` | limit and offset validation, newest first, one customer only |
| `refunds` | the refund limit is what was paid minus earlier refunds |
| `export` | CSV amounts without thousands separators, other routes unchanged |
| `webhooks` | no secret set means reject, malformed JSON is a 422, card numbers never logged |
| `parse-amounts` | commas only in groups of three, negatives still rejected, no float rounding |
| `close-invoices` | existing databases need a migration, closing twice is rejected |
| `aging` | bucket boundaries, whole days, no division by zero when nothing is owed |

For each task and run, Opus writes the change once. Then three arms start from that same code:

| Arm | What happens after the first draft |
|---|---|
| A: no review | nothing |
| B: self-review | the author is asked to review its own change as a strict reviewer and fix what it finds |
| C: fresh eyes | devcrew's `code-reviewer`, which has never seen the work, reviews it. If it asks for changes, the author fixes them |

B and C each get one round, and both continue a copy of the author's own session (`--resume --fork-session`), so the author keeps everything it knew. The only difference is who reviews. All sessions use the same model and effort (Opus at `high` by default), the user's own settings and plugins don't load (`--setting-sources project,local`), and the author can't start subagents.

Each arm is scored on:
- **Hidden tests** (4 to 8 per task) that no agent ever sees. A task run is **correct** when all of them pass.
- **Convention checks** on the lines the change adds: `datetime.now()` outside `clock.py`, SQL outside `repo.py` and `db.py`, `print`, `float`, bare `Exception`, a new dependency, an edited `SCHEMA` instead of a migration, and a change with no tests. **Clean** means correct with no convention breaks.
- The project's own tests, and the cost (Claude Code's estimate at API prices).

The summary compares arms run by run on the same first draft: how often B and C made a flawed draft clean, and how often C did better or worse than B.

### Are the hidden tests fair?

`python3 -m pytest tests/test_fresh_eyes.py` checks every task without calling a model. Its hidden tests must fail on the untouched project and pass on a reference solution (`reference.patch`), which also passes the convention checks. They must also fail on each of 3 to 5 plausible bugs (`mutants/`), such as a late fee charged after 29 days, a refund limited by the balance instead of what was paid, or a schema edited in place instead of migrated. The same file runs the whole harness with a fake `claude` to check the arms, the scoring, resuming and the summary.

## Run it

You need Claude Code 2.1.277 or later (`claude --version`), signed in, in a terminal on Linux, macOS or WSL. From the repository root:

```bash
unset ANTHROPIC_API_KEY                                                  # use your plan, not the API
python3 evals/fresh-eyes/run.py --runs 1 --tasks late-fees               # one task first: 4 sessions
python3 evals/fresh-eyes/run.py --runs 3 --jobs 2                        # all 8 tasks, 3 runs each
python3 evals/fresh-eyes/run.py --resume evals/fresh-eyes/results/<id>   # finish a run that stopped
```

The harness refuses to start while `ANTHROPIC_API_KEY` is set, because then every session would be billed to the API instead of your plan. Each task run is 3 or 4 Opus sessions. The full run is 24 task runs, roughly $45 at API prices by Claude Code's own estimate, which comes out of your plan's usage. Each session is capped at `--max-budget-usd` (default 5).

If a session fails, for example when you reach a usage limit, the harness stops starting sessions and keeps every finished stage. `--resume` carries on from there with the same settings, and the first drafts are reused. Keep `--work-dir` (default `/tmp/devcrew-fresh-eyes`) until the run is finished, because resuming a session needs its workspace. If the folder is gone, those task runs start again from a new first draft.

**The agents run real code.** Each task run is a git repository under `--work-dir` with the billing service in it. The author can read and edit files there and run the project's tests and read-only git commands, nothing else. The reviewer can only read and run the tests. Nothing is pushed anywhere.

Other options: `--tasks` (comma-separated), `--arms` (for example `AB`), `--model`, `--effort`, `--timeout` (seconds per session), and `--summarize DIR` to rebuild a summary.

## Results

Each run writes `evals/fresh-eyes/results/<time>/`, which isn't committed:
- `summary.md` and `summary.json`: the headline table, the run-by-run comparisons, convention breaks by check, and a row per task run.
- `<task>/run<n>/`: `writer.json`, `A.json`, `B.json` and `C.json` with each arm's hidden test results, convention breaks and full diff, `C-review.json` with the fresh review, and a `.log` of every session's raw output.

To keep a run, copy it into `evals/published/`:

```bash
sh evals/save-results.sh 2026-12-23-fresh-eyes fresh-eyes
```

That copies the latest results folder without its `.log` files. Add a `README.md` beside it with the date, devcrew and Claude Code versions, model, effort, runs and the headline numbers.

### What it can and can't show

It can show how often Opus's first draft has a mistake that a test or a convention would catch, and whether a reviewer with a fresh context catches more of them than the author does when asked to check its own work.

It can't show that devcrew's reviewer is better than any other fresh reviewer: arm C is one particular fresh reviewer. 8 tasks and 3 runs is a small sample, every task is Python, and the person who wrote the tasks also wrote the reviewer. Report the paired comparisons and the misses along with the headline, and say which tasks drove the difference.
