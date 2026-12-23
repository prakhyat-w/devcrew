# devcrew

A small engineering team for [Claude Code](https://code.claude.com). A **coordinator** plans your project, a **code writer** implements one task at a time, and a **strict code reviewer** has to approve every change before it's pushed. Each task ends as a pull request that only you can merge. When you want a second opinion on a plan or a decision, a **consultant** that works for you, not the coordinator, checks it. Every run is logged so you can see how the team actually performed.

```mermaid
flowchart LR
    You([You: the brief]) --> C[Coordinator<br/>plans docs/PLAN.md]
    C -->|task| W[Code writer]
    W -->|finishes| G{{Quality gate<br/>.devcrew/check.sh}}
    G -->|fails: sent back with output| W
    G -->|passes| R[Code reviewer<br/>read-only]
    R -->|must-fix list| W
    R -->|APPROVED| PR[Branch + PR on GitHub]
    PR --> M([You review and merge])
    M -->|next task| C
    You -.->|/devcrew:consult| K[Consultant<br/>read-only, checks facts]
    K -.->|numbered advice| You
```

## What makes it different

- **Tests are enforced, not requested.** When the writer finishes, a hook runs your checks. If they fail, the writer is sent back with the failing output, up to three times by default. Instructions alone can't skip this.
- **The reviewer has no stake in the code.** It has no edit tools, a hook stops it from changing the branch or deleting files, it runs on Opus at high effort, and only sees the task and the diff, not the writer's opinion of its own work. Every finding must cite a file and line and carry a category: `bug`, `security`, `acceptance`, `slop`, `tests`, `scope`, `deps` or `consistency`.
- **Guardrails are hooks too, and they fail closed.** Agents can't push to `main`, force-push, merge PRs, read `.env` files, or change devcrew's own settings. If Python is missing, the guard blocks the action instead of silently skipping its check.
- **A second opinion that works for you.** `/devcrew:consult` hands the coordinator's latest reply to a separate consultant that can't see the conversation, so it gets the coordinator's exact words and not its summary. It reads the repo and your goals, checks claims on the web, and returns numbered recommendations. You approve them by number, and the coordinator applies only those. `/devcrew:brief` has it draft or update your project brief.
- **The reviewer is benchmarked.** Suites of seeded bugs and clean near-misses measure how often it catches real problems and how often it approves good code, against plain Claude Code on the same requests. A second experiment measures what a fresh reviewer catches in Opus's own first drafts, against Opus reviewing itself. See [the benchmark](#benchmark).
- **It measures itself.** Every writer, reviewer and consultant run is logged. `/devcrew:stats` reports review rounds, the first-pass approval rate, findings by category, how often the gate caught failing code, lines changed, and tokens per agent.
- **It keeps a journal for you.** `.devcrew/journal.md` fills in by itself: every review with its full must-fix list, every time the test gate sent the writer back (with the failing output), and every PR as it's opened. Add your own notes with `/devcrew:note`. It's the record you'll want when writing up the project.
- **It stays out of your other repos.** Every hook is a no-op in a repository without a `.devcrew/` folder.

## Install

From your terminal:

```bash
claude plugin marketplace add prakhyat-w/devcrew
claude plugin install devcrew@devcrew
```

Or inside a Claude Code session:

```text
/plugin install devcrew --marketplace prakhyat-w/devcrew
```

In the VS Code extension, type `/plugins` in the chat panel, add the `prakhyat-w/devcrew` marketplace, and install **devcrew**.

**Requirements:** Claude Code 2.1.295 or later (CLI or VS Code extension) on a paid Claude plan, `git`, the [GitHub CLI](https://cli.github.com) signed in with `gh auth login`, Python 3.10+, and `sh`. On Windows, use WSL, or Git Bash (it comes with Git for Windows). devcrew finds Python as `python3`, `python` or `py -3`; set `DEVCREW_PYTHON` to its full path if it's somewhere else. On Windows without Git Bash, Claude Code can't run devcrew's hooks, and because the guard fails closed it then blocks tool calls in every project, so install Git for Windows first.

## Quick start

1. **Set up the repo.** In a session opened in your repository, run:
   ```text
   /devcrew:init
   ```
   This creates `.devcrew/check.sh` (the quality gate), `.devcrew/config.json` (settings), a `CLAUDE.md` template, `docs/OWNER.md` (your goals, for the consultant), and `.gitignore` entries. It also sets `"agent": "devcrew:coordinator"` in `.claude/settings.json`, so new sessions start as the coordinator.
2. **Fill in `docs/OWNER.md`**, then **commit to `main` yourself.** The agents can't push there:
   ```bash
   git add . && git commit -m "Set up devcrew" && git push
   ```
3. **Open a new session and give it a brief:**
   > Build a REST API for tracking book loans with FastAPI and SQLite. Task 1: set up the project and make .devcrew/check.sh run pytest and ruff. Write docs/PLAN.md, then stop so I can review it.
4. **Approve the plan.** The coordinator then works through the tasks. After each PR it posts a short status report:
   ```text
   Done:     #2 Loan endpoints — https://github.com/you/app/pull/3 (review rounds: 2)
   Next:     #3 Overdue notifications
   ```
5. **Review and merge each PR**, then tell it `merged, continue`. Not sure about a decision it made? Run `/devcrew:consult`.

## What's in the plugin

| Component | What it does |
|---|---|
| `agents/coordinator.md` (Opus) | Plans, creates branches, delegates, gates, opens PRs, reports. Never writes application code. |
| `agents/code-writer.md` (Sonnet) | Implements one task with the smallest change that meets the acceptance check, plus tests. Never commits. |
| `agents/code-reviewer.md` (Opus, high effort) | Reviews the diff against the default branch and runs the checks, without editing anything. Returns `APPROVED` or a tagged must-fix list. |
| `agents/consultant.md` (Opus, high effort) | Your second opinion. Reads only inside the project, writes only the brief, can search the web, never talks to the coordinator. Only you start it. |
| `hooks/` + `scripts/guard.py` | Blocks force-pushes, pushes to protected branches, merging PRs (with `gh pr merge` or the API), reading `.env` files and edits to `.devcrew/config.json`, and keeps the consultant read-only. Also checks commands inside `bash -c`, `eval` and `$(...)`. |
| `hooks/` + `scripts/subagent_stop.py` | Runs the quality gate when the writer finishes, and logs every writer and reviewer run. |
| `hooks/` + `scripts/session_usage.py` | Logs the coordinator's token usage. |
| `hooks/` + `scripts/capture_message.py` | Saves the coordinator's last three replies for the consultant. |
| `hooks/` + `scripts/pr_log.py` | Adds each PR the coordinator opens to the journal. |
| `/devcrew:init` | Sets up a repository. Safe to run again. |
| `/devcrew:stats` | Turns the run log into a report. `--out docs/devcrew-stats.md` saves it. |
| `/devcrew:note <text>` | Adds your own note to the journal, word for word. |
| `/devcrew:consult [question]` | A second opinion on the coordinator's latest reply, or on whatever you ask. |
| `/devcrew:brief [idea or change]` | Drafts `docs/BRIEF.md` for a new project, or updates the brief of an existing one. |
| `scripts/run.sh` | Finds Python for every hook and skill, on Linux, macOS and Windows. |
| `evals/` | The reviewer benchmark and the fresh-eyes experiment. |

## The quality gate

`.devcrew/check.sh` is a plain shell script. A non-zero exit fails the gate:

```sh
#!/usr/bin/env sh
set -e
pytest -q
ruff check .
mypy src
```

The coordinator's first task in a new repo fills this in. Until then the gate passes with a reminder.

## Second opinions

```text
/devcrew:consult
/devcrew:consult Is a background job queue overkill for task 4, or do we need it now?
```

The consultant starts with no memory, so `/devcrew:init` creates `docs/OWNER.md` for your goals, constraints, settled decisions and risk tolerance. Its advice is only as specific as that file.

It gets the coordinator's last three replies (a hook saves them), the repo's state and open PRs, and reads the brief, plan, journal and code itself. It's told to look for what's wrong first, to check facts against primary sources, and to say when it couldn't verify something. It can be wrong too, which is why nothing it says is applied until you approve it:

```text
Consultant review:
Verdict: AGREE WITH CHANGES
R1. Index loans.due_date before adding the overdue job — the query scans the whole table — src/loans/queries.py:41
R2. ...
Which should I apply: all, R1 R2, or none?
```

Answer `R1`, and the coordinator applies R1 only and records `owner approved R1; declined R2` in `docs/PLAN.md`. Every consultant run is also in the journal.

`/devcrew:brief` works the same way but writes the brief, the one file the consultant may change. It researches the space, current library versions and licenses, and puts what it needs from you under "Open questions for the owner" at the top. Commit the brief before running it again, so you can review its changes as a diff.

## Settings

`.devcrew/config.json` holds devcrew's settings. Only you edit it: a hook blocks agents from changing it.

| Setting | Default | What it does |
|---|---|---|
| `max_fix_rounds` | `2` | Review-and-fix rounds per task before the coordinator stops and reports a blocker (0 to 5). |
| `gate_max_attempts` | `3` | Times the quality gate runs before the writer is let go with failing checks (1 to 5). |
| `gate_timeout_seconds` | `540` | How long `.devcrew/check.sh` may run (30 to 570). |
| `protected_branches` | `[]` | Branches agents can't push to, besides `main`, `master` and the repo's default branch. |
| `allow_force_with_lease` | `false` | Lets agents run `git push --force-with-lease` on feature branches, for example after a rebase. `--force` stays blocked. |

Without the file, the defaults apply. A value out of range or an unknown key falls back to the default, with a warning in `/devcrew:init` and `/devcrew:consult`.

## Stats

The log lives in `.devcrew/runs.jsonl`, one JSON object per agent run, and is ignored by git. `/devcrew:stats` reports:

- tasks reviewed and approved, and the share approved on the first review
- review rounds per task
- reviewer findings by category
- how many times the gate sent the writer back, and on how many tasks
- lines added and removed
- input, cached and output tokens for the coordinator, writer and reviewer

Token counts are read from Claude Code's session transcripts. Treat them as close estimates, not billing data.

## The journal

`.devcrew/journal.md` is plain Markdown, newest entries at the bottom, and ignored by git. A typical stretch looks like:

```markdown
### 2026-12-19 14:03 · `feat/2-settings` · Writer finished: checks passed (4 files, +180 / -2)
### 2026-12-19 14:06 · `feat/2-settings` · Review: CHANGES REQUIRED

1. [security] src/app/settings.py:41 — logs the full DATABASE_URL, password included — log the host only
### 2026-12-19 14:15 · `feat/2-settings` · Review: APPROVED
### 2026-12-19 14:16 · `feat/2-settings` · PR opened: feat: settings and structured logging — https://github.com/you/app/pull/2
```

(That excerpt shows the format; your entries come from your own runs.)

## Benchmark

Pull requests with planted problems that the projects' passing tests miss, plus clean ones a good reviewer should approve. [`claude plugin eval`](https://code.claude.com/docs/en/plugin-evals) runs each with devcrew and without it, so the score difference is what devcrew's reviewer adds over plain Claude Code. Scoring is deterministic: no model grades another model.

- **`evals/reviewer/`: 15 small cases** with one problem each, such as SQL injection or an off-by-one. In [the first run](evals/published/2026-12-22-reviewer-v1/README.md), devcrew and plain Claude Code both scored 100%, at 57% more cost for devcrew: these are too easy to tell them apart, so they serve as a smoke test.
- **`evals/reviewer-hard/`: 10 multi-file cases** on a billing service with conventions in `CLAUDE.md`, two problems per seeded case, and decoys that look wrong but aren't. In [the first run](evals/published/2026-12-22-reviewer-hard/README.md), both arms again scored the same.
- **`evals/fresh-eyes/`: nothing planted.** Opus writes 8 real changes to the billing service, then the same first draft goes three ways: no review, the author reviewing itself, and devcrew's reviewer, which hasn't seen the work. Hidden tests the agents never see, plus convention checks, score each. It asks whether a second pair of eyes catches what the author misses, not whether devcrew's reviewer beats other reviewers. See [its README](evals/fresh-eyes/README.md).

```bash
SUITE=reviewer-hard sh evals/run-reviewer.sh --no-publish
python3 evals/fresh-eyes/run.py --runs 1 --tasks late-fees
```

[evals/README.md](evals/README.md) explains the cases, the scoring, how to read the results and their limits.

## What devcrew runs and stores

devcrew runs on your machine. Its hooks only act in repositories that contain a `.devcrew/` folder; everywhere else they exit immediately.

- **Before every Bash, Read, Grep, Glob, Write, Edit and WebFetch tool call:** `scripts/guard.py` checks the command, file path or URL and blocks force-pushes, pushes to protected branches, merging PRs (with gh or GitHub's API), reading `.env` files, overwriting or staging one, a recursive `grep` that would print one, and changing `.devcrew/config.json` or deleting `.devcrew/`. It checks commands inside `bash -c`, `eval`, `$(...)`, `find -exec`, wrappers like `sudo` and `xargs`, and heredocs fed to a shell, and ignores text that doesn't run, such as comments, commit messages and PR bodies. For the consultant it blocks every write except the brief, every command outside a short read-only list, shell variables, reads outside the project, and fetching URLs with a query string or a long path. For the reviewer it blocks git commands that change the branch, and deleting, moving or editing files in the project.
- **After every Bash tool call:** `scripts/pr_log.py` checks whether it was `gh pr create`, and if so adds the PR's title and link to the journal.
- **When code-writer finishes:** `scripts/subagent_stop.py` runs your project's `.devcrew/check.sh`, a script you write and control, and records the result.
- **When code-reviewer finishes:** the same script records the verdict, the finding categories, and the text of the must-fix findings.
- **When the consultant finishes:** the same script records its verdict and adds its recommendations to the journal.
- **At the end of each turn:** `scripts/session_usage.py` reads Claude Code's local transcript file to count tokens, and `scripts/capture_message.py` saves the coordinator's reply to `.devcrew/state/messages.json` (the last three).
- **When you run `/devcrew:consult` or `/devcrew:brief`:** `scripts/consult_context.py` reads those saved replies, `git status` and `git log`, and lists open PRs with `gh pr list`.
- **What it writes:** `.devcrew/runs.jsonl` (token counts, models, branch names, verdicts, diff sizes), `.devcrew/journal.md` (the entries above, including the reviewer's findings and the tail of failing check output), and `.devcrew/state/`. `/devcrew:init` also creates `.devcrew/check.sh`, `.devcrew/config.json`, `CLAUDE.md` and `docs/OWNER.md`, sets `"agent"` in `.claude/settings.json`, and adds lines to `.gitignore`.
- **Network:** the scripts make no requests of their own apart from `gh pr list`. The agents push branches and open PRs with your own `git` and `gh` credentials, and the consultant uses Claude Code's web search and fetch tools to check facts.

devcrew is built for Claude Code. In claude.ai chat, agents and hooks don't load.

## Customize

- **Settings:** see [Settings](#settings).
- **Models and effort:** edit `model` and `effort` in the frontmatter of `agents/*.md`.
- **Use the coordinator only some of the time:** remove `"agent"` from `.claude/settings.json` and mention `@agent-devcrew:coordinator` when you want it.

## Limitations

- An approved PR is not a guarantee. The reviewer reads code and runs your checks, so its review is only as good as your tests. Read the PRs before you merge them.
- Subagents are used instead of Claude Code's experimental agent teams, because they cost fewer tokens and the work is sequential anyway.
- The writer and reviewer share one working tree, so tasks run one at a time.
- The guard is a guardrail, not a sandbox. It stops the direct ways an agent could push, merge, read secrets or change devcrew's settings, which is what goes wrong in practice; it can't stop an agent that writes and runs a script to get around it. Where your GitHub plan allows it, branch protection on `main` is the backstop.
- The consultant can still search the web and fetch short URLs, so a prompt injection in something it reads (a PR title from a stranger, a web page) could in theory leak a little through a URL. Its context marks that material as data, and the guard keeps its file access inside the project and away from `.env` files. Keep this in mind on public repos.
- The consultant reads the files in your current checkout. For a PR on another branch it reads the diff with `gh pr diff`.

## Development

```bash
python3 -m pytest -q                  # hook script and benchmark-case tests
sh evals/run-reviewer.sh              # the reviewer benchmark (uses your plan's usage)
python3 evals/fresh-eyes/run.py       # the fresh-eyes experiment (uses your plan's usage)
claude plugin validate --strict .     # manifest and frontmatter checks
claude --plugin-dir .                 # try the plugin from this checkout
```

## License

MIT
