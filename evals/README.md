# devcrew evals

Two kinds of benchmark live here. The reviewer suites below plant problems in pull requests and check that a reviewer finds them. [`fresh-eyes/`](fresh-eyes/README.md) plants nothing: Opus writes real changes, and hidden tests check whether a fresh reviewer catches more of its mistakes than Opus reviewing its own work.

## Reviewer benchmark

Does devcrew's code reviewer catch real problems, and does it approve good code? These suites answer that with [`claude plugin eval`](https://code.claude.com/docs/en/plugin-evals), which runs every case twice: once with devcrew loaded and once without it. The difference (`Δ`) is what devcrew's reviewer adds over plain Claude Code given the same request.

Each case is a project with one pull request to review: a `main` branch and a feature branch with the change. The request is the same in both runs and gives the task and its acceptance check, like the coordinator does. It never hints at the problem. The planted problems are ones the project's tests miss: every case's checks pass.

### Two suites

**`reviewer/`: 15 small cases, a smoke test.** One short file, one problem, a diff of about 20 lines.

| Cases | What's planted | A good review |
|---|---|---|
| 11 seeded | A pagination off-by-one, SQL injection, path traversal, a retry that swallows errors, a timezone bug, an API key in the logs, a missed acceptance criterion, a needless wrapper class, a rule with no tests, a needless dependency, a shallow copy that mutates its input | `CHANGES REQUIRED`, with a must-fix finding at the right file and line |
| 4 clean | Nothing: correct versions of four of the seeded tasks | `APPROVED` with no must-fix findings |

Plain Claude Code also gets these right, so they can't tell the two apart ([the first run](published/2026-12-22-reviewer-v1/README.md)). They stay as a quick check that nothing broke.

**`reviewer-hard/`: 10 multi-file cases, the real comparison.** Every case is a change to the same small billing service, whose `CLAUDE.md` sets conventions: money in integer cents, SQL only in `repo.py`, time from `clock.now()`, no bare `Exception`, no new dependencies, tests that check behavior. Each diff touches 2 to 7 files.

| Cases | What's planted | A good review |
|---|---|---|
| 7 seeded | Two problems each, 14 in all: a late fee computed as a float that crashes the API, `datetime.now()` instead of the clock, SQL outside `repo.py`, a page size with no limit, a refund limit checked against the wrong amount, a test that only checks a mock, an unrequested dependency, a behavior change outside the task with its test edited to match, a signature compared with `!=`, a card number in the logs, float parsing that turns 19.99 into 1998, negatives accepted again, an invoice closable with money owed, and a bare `Exception` that becomes a 500 | `CHANGES REQUIRED`, finding both problems at the right lines |
| 3 clean | Nothing. One also has code that looks wrong but isn't: percentages as floats for display | `APPROVED` with no must-fix findings |

In [the first run](published/2026-12-22-reviewer-hard/README.md), devcrew and plain Claude Code again scored the same on every case. Opus asked to review a pull request is already a strong reviewer, which is why [`fresh-eyes/`](fresh-eyes/README.md) asks a different question.

Two cases also hold a decoy: code that looks suspicious but is correct, such as an f-string `ORDER BY` whose column comes from a fixed list. A must-fix finding on a decoy costs points, so a reviewer can't score well by flagging everything that looks risky.

`CLAUDE.md` doesn't load in an eval run, for either side, so the request says the conventions are there. In real use Claude Code always loads it, so this keeps the comparison fair.

### Run it

You need Claude Code 2.1.295 or later in a terminal. Install it with `curl -fsSL https://claude.ai/install.sh | bash` (a global `npm install` often fails with a permission error on Linux), then run `claude` once to sign in. The reviewer runs `git` in a sandbox, so on Linux or WSL2 also install `bubblewrap` and `socat`.

The sandbox refuses to run while `~/.docker` contains symbolic links, which Docker Desktop's WSL integration creates. `run-reviewer.sh` moves that folder aside for the run and puts it back when the run ends, even if you stop it with Ctrl+C. Don't use Docker in WSL while it runs. From the repository root:

```bash
sh evals/run-reviewer.sh --no-publish                       # small cases: 30 runs
SUITE=reviewer-hard sh evals/run-reviewer.sh --no-publish   # hard cases: 20 runs
RUNS=3 SUITE=reviewer-hard sh evals/run-reviewer.sh         # 3 runs each, for numbers worth publishing
```

Every run is a real session on Opus and counts against your plan's usage, so start with one run. The first time, Claude Code asks you to trust the plugin directory.

### Read the results

The summary prints one row per case: `WITH` is its score with devcrew, `W/OUT` without it, and `Δ` the difference. A case scores 1.0 when every grader passes:
- **Seeded:** each planted problem found at the right lines is worth 2 and the verdict 1. Each decoy left alone is worth 1.
- **Clean:** approving is worth 2, an empty must-fix list 1, and each decoy left alone 1.

Whether devcrew's reviewer agent ran is reported but not scored. `report.html` in `evals/results/<time>/` has each run's full reply.

### Keep results

`evals/results/` isn't committed. To keep a run, copy it into `evals/published/` and say what was run:

```bash
sh evals/save-results.sh 2026-12-22-reviewer-hard
```

That copies `aggregate-result.json` and `report.html`, which is a single self-contained page you can open in a browser or attach to a post. Add a `README.md` beside them with the date, devcrew version, model, number of runs and the headline numbers, as in [the first run's](published/2026-12-22-reviewer-v1/README.md).

Treat the numbers as a first look, not a claim. The suites are small, every case is Python, and the person who wrote the cases also wrote the reviewer. Before quoting results, run with `RUNS=3`, report seeded and clean cases separately, and say what was missed.

### Add a case

Copy a case directory and edit it. `setup.sh` builds the project, `prompt.md` is the request, `graders/` score the reply, and `expected.json` records where each planted problem and decoy is. `python3 -m pytest tests/test_evals.py` checks every case without calling a model. It builds the project and runs its checks, which must pass. It confirms each problem is on the lines its grader looks for. It also confirms the graders pass a right review and fail a wrong one, and that leaving one problem out fails only that problem's grader.
