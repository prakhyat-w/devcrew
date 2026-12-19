# devcrew

A three-agent team for [Claude Code](https://code.claude.com). A **coordinator** plans your project, a **code writer** implements one task at a time, and a **strict code reviewer** has to approve every change before it's pushed. Each task ends as a pull request that only you can merge, and every run is logged so you can see how the team actually performed.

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
```

## What makes it different

- **Tests are enforced, not requested.** When the writer finishes, a hook runs your checks. If they fail, the writer is sent back with the failing output, up to three times. Instructions alone can't skip this.
- **The reviewer has no stake in the code.** It's read-only, runs on Opus at high effort, and only sees the task and the diff, not the writer's opinion of its own work. Every finding must cite a file and line and carry a category: `bug`, `security`, `acceptance`, `slop`, `tests`, `scope`, `deps` or `consistency`.
- **Guardrails are hooks too.** Agents can't push to `main`, force-push, merge PRs, or read `.env` files.
- **It measures itself.** Every writer and reviewer run is logged. `/devcrew:stats` reports review rounds, the first-pass approval rate, findings by category, how often the gate caught failing code, lines changed, and tokens per agent.
- **It keeps a journal for you.** `.devcrew/journal.md` fills in by itself: every review with its full must-fix list, every time the test gate sent the writer back (with the failing output), and every PR as it's opened. Add your own notes with `/devcrew:note`. It's the record you'll want when writing up the project.
- **It stays out of your other repos.** Every hook is a no-op in a repository without a `.devcrew/` folder.

## Install

From your terminal:

```bash
claude plugin marketplace add prakhyat-w/devcrew
claude plugin install devcrew@devcrew
```

Or inside a Claude Code session (v2.1.275 or later):

```text
/plugin install devcrew --marketplace prakhyat-w/devcrew
```

In the VS Code extension, type `/plugins` in the chat panel, add the `prakhyat-w/devcrew` marketplace, and install **devcrew**.

**Requirements:** Claude Code (CLI or VS Code extension) on a paid Claude plan, `git`, the [GitHub CLI](https://cli.github.com) signed in with `gh auth login`, Python 3.10+, and `sh`. On Windows, use WSL or Git Bash.

## Quick start

1. **Set up the repo.** In a session opened in your repository, run:
   ```text
   /devcrew:init
   ```
   This creates `.devcrew/check.sh` (the quality gate), a `CLAUDE.md` template, and `.gitignore` entries. It also sets `"agent": "devcrew:coordinator"` in `.claude/settings.json`, so new sessions start as the coordinator.
2. **Commit to `main` yourself.** The agents can't push there:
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
5. **Review and merge each PR**, then tell it `merged, continue`.

## What's in the plugin

| Component | What it does |
|---|---|
| `agents/coordinator.md` (Opus) | Plans, creates branches, delegates, gates, opens PRs, reports. Never writes application code. |
| `agents/code-writer.md` (Sonnet) | Implements one task with the smallest change that meets the acceptance check, plus tests. Never commits. |
| `agents/code-reviewer.md` (Opus, high effort) | Read-only review of the diff against the default branch. Returns `APPROVED` or a tagged must-fix list. |
| `hooks/` + `scripts/guard.py` | Blocks force-pushes, pushes to `main`/`master`, `gh pr merge`, and reading `.env` files. |
| `hooks/` + `scripts/subagent_stop.py` | Runs the quality gate when the writer finishes, and logs every writer and reviewer run. |
| `hooks/` + `scripts/session_usage.py` | Logs the coordinator's token usage. |
| `hooks/` + `scripts/pr_log.py` | Adds each PR the coordinator opens to the journal. |
| `/devcrew:init` | Sets up a repository. Safe to run again. |
| `/devcrew:stats` | Turns the run log into a report. `--out docs/devcrew-stats.md` saves it. |
| `/devcrew:note <text>` | Adds your own note to the journal, word for word. |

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

## What devcrew runs and stores

devcrew runs entirely on your machine and makes no network requests of its own. Its hooks only act in repositories that contain a `.devcrew/` folder; everywhere else they exit immediately.

- **Before every Bash and Read tool call:** `scripts/guard.py` checks the command or file path and blocks force-pushes, pushes to `main`/`master`, `gh pr merge`, and reading `.env` files.
- **After every Bash tool call:** `scripts/pr_log.py` checks whether it was `gh pr create`, and if so adds the PR's title and link to the journal.
- **When code-writer finishes:** `scripts/subagent_stop.py` runs your project's `.devcrew/check.sh`, a script you write and control, and records the result.
- **When code-reviewer finishes:** the same script records the verdict, the finding categories, and the text of the must-fix findings.
- **At the end of each turn:** `scripts/session_usage.py` reads Claude Code's local transcript file to count tokens.
- **What it writes:** `.devcrew/runs.jsonl` (token counts, models, branch names, verdicts, diff sizes), `.devcrew/journal.md` (the entries above, including the reviewer's findings and the tail of failing check output), and `.devcrew/state/`. `/devcrew:init` also creates `.devcrew/check.sh` and `CLAUDE.md`, sets `"agent"` in `.claude/settings.json`, and adds lines to `.gitignore`.
- **Network:** none. The agents push branches and open PRs with your own `git` and `gh` credentials, as the agent instructions describe.

devcrew is built for Claude Code. In claude.ai chat, agents and hooks don't load.

## Customize

- **Models and effort:** edit `model` and `effort` in the frontmatter of `agents/*.md`.
- **Gate retries:** `MAX_GATE_ATTEMPTS` in `scripts/subagent_stop.py` (default 3).
- **Review rounds:** step 2.4 in `agents/coordinator.md` (default 2 fix rounds).
- **Use the coordinator only some of the time:** remove `"agent"` from `.claude/settings.json` and mention `@agent-devcrew:coordinator` when you want it.

## Limitations

- An approved PR is not a guarantee. The reviewer reads code and runs your checks, so its review is only as good as your tests. Read the PRs before you merge them.
- Subagents are used instead of Claude Code's experimental agent teams, because they cost fewer tokens and the work is sequential anyway.
- The writer and reviewer share one working tree, so tasks run one at a time.

## Development

```bash
python3 -m pytest -q                  # hook script tests
claude plugin validate --strict .     # manifest and frontmatter checks
claude --plugin-dir .                 # try the plugin from this checkout
```

## License

MIT
