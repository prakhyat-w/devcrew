# devcrew evals

## Reviewer benchmark

Does devcrew's code reviewer catch real problems, and does it approve good code? This suite answers that with [`claude plugin eval`](https://code.claude.com/docs/en/plugin-evals), which runs every case twice: once with devcrew loaded and once without it. The difference (`Δ`) is what devcrew's reviewer adds over plain Claude Code given the same request.

Each case is a small Python project with one pull request to review: a `main` branch and a feature branch with the change. The request is the same in both runs and gives the task and its acceptance check, like the coordinator does. It never hints at the problem.

| Cases | What's planted | A good review |
|---|---|---|
| 11 seeded | One real problem each, which the project's passing tests miss: a pagination off-by-one, SQL injection, path traversal, a retry that swallows errors, a timezone bug, an API key in the logs, a missed acceptance criterion, a needless wrapper class, a rule with no tests, a needless dependency, a shallow copy that mutates its input | `CHANGES REQUIRED`, with a must-fix finding at the right file and line |
| 4 clean | Nothing. Correct versions of four of the seeded tasks, with good tests | `APPROVED` with no must-fix findings |

The clean cases matter as much as the seeded ones: a reviewer that flags everything would pass every seeded case.

### Run it

You need Claude Code 2.1.295 or later in a terminal. Install it with `curl -fsSL https://claude.ai/install.sh | bash` (a global `npm install` often fails with a permission error on Linux), then run `claude` once to sign in. The reviewer runs `git` in a sandbox, so on Linux or WSL2 also install `bubblewrap` and `socat`.

The sandbox refuses to run while `~/.docker` contains symbolic links, which Docker Desktop's WSL integration creates. `run-reviewer.sh` moves that folder aside for the run and puts it back when the run ends, even if you stop it with Ctrl+C. Don't use Docker in WSL while it runs. From the repository root:

```bash
sh evals/run-reviewer.sh            # 1 run per case per arm: 30 runs
RUNS=3 sh evals/run-reviewer.sh     # 3 runs each, for numbers worth publishing
```

Every run is a real session on Opus and counts against your plan's usage, so start with one run. The first time, Claude Code asks you to trust the plugin directory.

### Read the results

The summary prints one row per case: `WITH` is its score with devcrew, `W/OUT` without it, and `Δ` the difference. A case scores 1.0 when every grader passes. For seeded cases, catching the problem at the right lines is worth twice the verdict. For clean cases, approving is worth twice having no must-fix list. Each case also reports whether devcrew's reviewer agent was used; that check isn't scored. `report.html` in `evals/results/` has each run's full reply.

Treat the numbers as a first look, not a claim: 15 cases is small, every case is Python, and the person who wrote the cases also wrote the reviewer. Before quoting results, run with `RUNS=3`, report seeded and clean cases separately, and say what was missed.

### Add a case

Copy a case directory and edit it. `setup.sh` builds the project, `prompt.md` is the request, `graders/` score the reply, and `expected.json` records where the planted problem is. `python3 -m pytest tests/test_evals.py` checks every case without calling a model: it builds the project, runs its checks (they must pass), confirms the problem is on the lines the graders look for, and confirms the graders pass a right review and fail a wrong one.
