<h1 align="center">devcrew</h1>

<div align="center">

![Four little robots and a smirking boss in goggles stand in front of a bank vault marked main](assets/icon.svg)

</div>

<p align="center"><em>A four-agent crew for your code heists.</em></p>

<div align="center">

[![Version](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Fprakhyat-w%2Fdevcrew%2Fmain%2F.claude-plugin%2Fplugin.json&query=%24.version&label=version&color=111827)](CHANGELOG.md)
[![CI](https://github.com/prakhyat-w/devcrew/actions/workflows/ci.yml/badge.svg)](https://github.com/prakhyat-w/devcrew/actions/workflows/ci.yml)
[![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-D97757)](https://code.claude.com/docs/en/plugins/overview)
[![License: MIT](https://img.shields.io/badge/license-MIT-111827)](LICENSE)

</div>

devcrew is a [Claude Code](https://code.claude.com) plugin that turns your brief into reviewed pull requests. The **Planner** cases the job, the **Hands** do the work, the **Inspector** checks every change before it leaves the building, and the **Fixer** gives you a second opinion when you want one. You're the Boss: nothing reaches `main` unless you merge it.

![Green tests didn't mean done: 8 of 8 first drafts passed every test, 8 of 8 were still sent back by the Inspector, 38 must-fix findings, 11 of them bugs](assets/stats.png)

## The crew

![The Planner (devcrew:coordinator), the Hands (devcrew:code-writer), the Inspector (devcrew:code-reviewer), the Fixer (devcrew:consultant), and you, the Boss](assets/crew.png)

The Inspector is the one that matters. It runs on Opus at high effort by default, can't edit anything, and only sees the task and the diff, never the writer's opinion of its own work. Every finding has to name a file and a line, and a category: `bug`, `security`, `acceptance`, `tests`, `slop`, `scope`, `deps` or `consistency`.

## How the job goes

![You write the brief, the Planner plans the task, the Hands write the change, the test gate must pass, the Inspector reviews, and a pull request goes to you to merge. Failing tests and CHANGES REQUIRED both send the work back to the Hands.](assets/job.png)

- **The tests are enforced, not requested.** When the Hands finish, a hook runs your checks. If they fail, the work goes straight back with the failing output, up to 3 times. An instruction can't skip it.
- **The Inspector sends back what tests miss.** Its must-fix list goes to the Hands, for up to 4 fix rounds before you're asked to decide.
- **Every pull request ends with you.** The crew opens it. Only you merge it.

## Caught in the wild

![Three findings that passed their tests: an environment variable that could make the scanner trust an attacker's CA, a ///evil.com redirect treated as staying on the same site, and tests that could never fail](assets/caught.png)

These come from the journal of a real project: a security scanner built with devcrew, with Sonnet writing and Opus reviewing. In 8 tasks, every first draft passed its tests, and the Inspector sent back all 8 with 38 must-fix findings. Not all of them were bugs: 14 were about not doing everything the task asked, 10 were weak or missing tests, and 11 were bugs.

## House rules

Nobody touches `main`. The first five are enforced by hooks, not by asking nicely:

- No pushing to `main`, `master` or your default branch, and no force-pushing.
- No merging pull requests, with `gh pr merge` or GitHub's API.
- No reading, staging or overwriting `.env` files.
- No changing devcrew's own settings in `.devcrew/config.json`.
- The Inspector can't change the branch. The Fixer can only read, apart from writing your brief.
- Every pull request needs an approved review of its latest change. That one is in the Planner's orders, and a hook flags any pull request opened without it, in the journal and in `/devcrew:stats`.

If Python is missing, the guard blocks the action rather than skipping its check. It's a guardrail, not a sandbox: it stops the direct ways an agent could break these rules, which is what goes wrong in practice, but not an agent that writes and runs a script to get around it. Every hook does nothing in a repository without a `.devcrew/` folder.

## Install

```bash
claude plugin marketplace add prakhyat-w/devcrew
claude plugin install devcrew@devcrew
```

Or inside a session: `/plugin install devcrew --marketplace prakhyat-w/devcrew`. In the VS Code extension, type `/plugins`, add the `prakhyat-w/devcrew` marketplace and install **devcrew**.

devcrew works in Claude Code only: the terminal, the IDE extensions and the desktop app's Code tab. claude.ai chat doesn't run a plugin's agents or hooks, so installing it there does nothing useful.

**Requirements:** Claude Code 2.1.328 or later on a paid Claude plan, `git`, the [GitHub CLI](https://cli.github.com) signed in with `gh auth login`, Python 3.10+ and `sh`. On Windows, use WSL or Git Bash (it comes with Git for Windows). devcrew finds Python as `python3`, `python` or `py -3`; set `DEVCREW_PYTHON` to its full path if it's somewhere else. On Windows without Git Bash, Claude Code can't run devcrew's hooks, and because the guard fails closed it then blocks tool calls in every project, so install Git for Windows first.

## Pull your first job

devcrew runs the whole job, from an idea to merged pull requests, not only the review.

![Once per project: /devcrew:init sets up the repo, you fill in OWNER.md and commit, the Fixer's /devcrew:brief writes BRIEF.md and you answer its open questions until none are left, the Planner writes PLAN.md, and you approve it, optionally after checking it with /devcrew:consult. For every task: the Hands write the change, the test gate runs check.sh, the Inspector reviews it read-only, and you merge the pull request, then say "merged, continue" for the next task.](assets/flow.png)

For a new project:

1. **Case the joint.** In a session opened in your repository, run `/devcrew:init`. It creates `.devcrew/check.sh` (the test gate), `.devcrew/config.json` (settings), a `CLAUDE.md` template, `docs/OWNER.md` and `.gitignore` entries, and sets `"agent": "devcrew:coordinator"` in `.claude/settings.json` so new sessions start with the Planner.
2. **Tell the crew who's boss.** Write the one-line description in `CLAUDE.md`, and your goals, constraints and settled decisions in `docs/OWNER.md`. The Fixer reads OWNER.md every time, so its advice is only as specific as that file. Change [settings](#settings) such as the models now if you want to. Then commit to `main` yourself, since the crew can't push there:
   ```bash
   git add . && git commit -m "chore: set up devcrew" && git push
   ```
3. **Draw up the plans with the Fixer.** Run `/devcrew:brief` with your idea in as much detail as you have:
   > /devcrew:brief A web app that lets small clinics book appointments by text message. Patients don't need an account. Clinics pay monthly.

   The Fixer researches similar products, the libraries and services it would use (current versions and licenses), and the risks, then writes `docs/BRIEF.md`: the goal, scope, security requirements, stack, milestones with acceptance checks, and a definition of done. What it needs from you goes under "Open questions for the owner" at the top, each with its recommended answer.
4. **Settle the open questions.** Read the brief, commit it, and answer with `/devcrew:brief here are my answers: …`. Repeat until none are left. Committing between rounds means each round's changes show up as a diff. To think something through without changing the brief, ask `/devcrew:consult` instead.
5. **Hand the brief to the Planner.** Start a new session, which opens as the Planner:
   > Plan from docs/BRIEF.md. Write docs/PLAN.md and stop so I can review it.

   Before you approve it, you can have the Fixer check the plan with `/devcrew:consult`.
6. **Approve the plan.** The crew works through the tasks and reports after each pull request:
   ```text
   Done:     #2 Loan endpoints — https://github.com/you/app/pull/3 (review rounds: 2)
   Next:     #3 Overdue notifications
   ```
7. **Review and merge each pull request**, then say `merged, continue`. Not sure about a call it made? Ask the Fixer. Start a new session at each milestone to keep token use down, and run `/devcrew:brief` again when the plan needs to change direction.

**Already have a project?** Skip steps 3 and 4, and give the Planner a brief in your own words:
> Add CSV export to the reports page. Task 1: make .devcrew/check.sh run pytest and ruff. Write docs/PLAN.md, then stop so I can review it.

## Commands

| Command | What it does |
|---|---|
| `/devcrew:init` | Sets up a repository. Safe to run again. |
| `/devcrew:consult [question]` | The Fixer's second opinion on the Planner's latest reply, or on whatever you ask. |
| `/devcrew:brief [idea or change]` | Has the Fixer draft `docs/BRIEF.md`, or update the brief you have. |
| `/devcrew:stats` | Turns the run log into a report. `--out docs/devcrew-stats.md` saves it. |
| `/devcrew:note <text>` | Adds your own note to the journal, word for word. |

## A second opinion from the Fixer

```text
/devcrew:consult
/devcrew:consult Is a background job queue overkill for task 4, or do we need it now?
```

The Fixer can't see your conversation, so it gets the Planner's exact words rather than a summary: the last three replies, the repository's state and open pull requests. It reads your brief, plan, journal and code itself, checks facts against primary sources, and says what it couldn't verify. Its advice comes as numbered recommendations, and nothing is applied until you approve it:

```text
Consultant review:
Verdict: AGREE WITH CHANGES
R1. Index loans.due_date before adding the overdue job — the query scans the whole table — src/loans/queries.py:41
R2. ...
Which should I apply: all, R1 R2, or none?
```

Answer `R1`, and the Planner applies R1 only and records `owner approved R1; declined R2` in `docs/PLAN.md`. The Fixer also gets its own previous review, so you can follow up: `/devcrew:consult About R3 from your last review: what if I keep the branch?`

It starts with no memory of your project, so `docs/OWNER.md` holds your goals, constraints, settled decisions and risk tolerance. Its advice is only as specific as that file.

## The journal and the stats

`.devcrew/journal.md` fills in by itself: every review with its full must-fix list, every time the test gate sent the work back (with the failing output), and every pull request as it's opened. Add your own notes with `/devcrew:note`. It's the record you'll want when you write the project up.

```markdown
### 2026-12-19 14:06 · `feat/2-settings` · Review: CHANGES REQUIRED

1. [security] src/app/settings.py:41 — logs the full DATABASE_URL, password included — log the host only
### 2026-12-19 14:15 · `feat/2-settings` · Review: APPROVED
```

`/devcrew:stats` reports review rounds, the first-pass approval rate, findings by category, how often the gate caught failing code, lines changed and tokens per agent. These are the real project's:

```text
Tasks: 27 (8 reviewed, 8 approved)
Reviews not recorded: 19 tasks had a review whose verdict devcrew couldn't read,
  so they're left out of the approval and review-round figures
Approved on the first review: 0 of 8 (0%)
Review rounds per reviewed task: 3.0
Must-fix findings from the reviewer: 38
```

The 19 unrecorded tasks come from an earlier version that couldn't always read the Inspector's verdict. That's fixed, and the stats keep those tasks out of the figures rather than counting them as failures.

## Settings

`.devcrew/config.json` holds devcrew's settings. Only you edit it: a hook blocks the crew from changing it.

| Setting | Default | What it does |
|---|---|---|
| `max_fix_rounds` | `4` | Review-and-fix rounds per task before the Planner stops and asks you (0 to 5). |
| `gate_max_attempts` | `3` | Times the test gate runs before the Hands are let go with failing checks (1 to 5). |
| `gate_timeout_seconds` | `540` | How long `.devcrew/check.sh` may run (30 to 570). |
| `protected_branches` | `[]` | Branches the crew can't push to, besides `main`, `master` and the default branch. |
| `allow_force_with_lease` | `false` | Lets the crew run `git push --force-with-lease` on feature branches, for example after a rebase. `--force` stays blocked. |
| `models` | `{}` | The model for the Hands and the Inspector, for example `{"writer": "opus"}`. Each of `writer` and `reviewer` takes `sonnet`, `opus`, `haiku` or `fable`. Without it, the Hands run on Sonnet and the Inspector on Opus. |

### Picking the models

To have Opus write as well as review:

```json
{ "models": { "writer": "opus" } }
```

The Planner passes the model each time it starts the Hands or the Inspector, and the guard blocks a start on any other model, so the setting holds and updates don't touch it. `/devcrew:stats` lists the models each agent ran on, so you can compare. Effort stays as each agent's file sets it, and the Fixer keeps its own model, because you start it with `/devcrew:consult`, not the Planner.

A stronger writer doesn't make the Inspector less useful. The review catches what the writer was sure about because it starts from fresh context and can't edit anything, not because it runs on a bigger model.

Without the file, the defaults apply. A value out of range or an unknown key falls back to the default, with a warning in `/devcrew:init` and `/devcrew:consult`. The test gate is `.devcrew/check.sh`, a plain shell script you control; a non-zero exit fails it. The Planner's first task in a new repository fills it in.

## FAQ

**Does the Inspector ever approve on the first try?** When the first draft is right, yes, and it gets out of the way. On the real project above: 0 of 8.

**Doesn't a second Opus run cost more?** Yes. Every review is another run, and every fix round is two more. On that project the Planner used the most tokens, because a long session re-reads its whole history on every turn. Starting a new session for each milestone keeps that down.

**Can the crew push to `main` if I tell it to?** No. The hook doesn't take orders. Push to `main` yourself.

**Is an approved pull request safe to merge without looking?** No. The Inspector reads the code and runs your checks, so it's only as good as your tests and your brief. Read the pull request, then merge.

## Limitations

- The Hands and the Inspector share one working tree, so tasks run one at a time.
- The crew uses subagents rather than Claude Code's experimental agent teams, because they cost fewer tokens and the work is sequential anyway.
- The Fixer can search the web and fetch short URLs, so a prompt injection in something it reads, such as a stranger's PR title or a web page, could in theory leak a little through a URL. Its context marks that material as data, and the guard keeps its file access inside the project and away from `.env` files. Keep this in mind on public repositories.
- The Fixer reads the files in your current checkout. For a pull request on another branch it reads the diff with `gh pr diff`.

## What devcrew runs and stores

devcrew runs on your machine, and its hooks only act in repositories with a `.devcrew/` folder.

- **Before every Bash, Read, Grep, Glob, Write, Edit, WebFetch and Agent tool call:** `scripts/guard.py` checks the command, path, URL or agent model against the house rules and settings above. It also checks commands inside `bash -c`, `eval`, `$(...)`, `find -exec`, wrappers like `sudo` and `xargs`, and heredocs fed to a shell, and ignores text that doesn't run, such as comments, commit messages and PR bodies.
- **After every Bash tool call:** `scripts/pr_log.py` notes each `gh pr create` in the journal, and flags a pull request opened without an approved review.
- **When the Hands finish:** `scripts/subagent_stop.py` runs your `.devcrew/check.sh` and records the result.
- **When the Inspector or the Fixer finishes:** the same script records the verdict and findings. For the Fixer it also keeps its whole last reply in `.devcrew/state/`, for the next `/devcrew:consult`.
- **At the end of each turn:** `scripts/session_usage.py` reads Claude Code's local transcript to count tokens, and `scripts/capture_message.py` saves the Planner's last three replies to `.devcrew/state/`.
- **When you run `/devcrew:consult` or `/devcrew:brief`:** `scripts/consult_context.py` reads those saved replies, `git status` and `git log`, and lists open pull requests with `gh pr list`.
- **What it writes:** `.devcrew/runs.jsonl` (token counts, models, branch names, verdicts, diff sizes), `.devcrew/journal.md`, and `.devcrew/state/`. `/devcrew:init` also creates `.devcrew/check.sh`, `.devcrew/config.json`, `CLAUDE.md` and `docs/OWNER.md`, sets `"agent"` in `.claude/settings.json`, and adds lines to `.gitignore`.
- **Network:** the scripts make no requests of their own apart from `gh pr list`. The manifest declares the hosts this reaches, `github.com` and `api.github.com`. The crew pushes branches and opens pull requests with your own `git` and `gh` credentials, and the Fixer uses Claude Code's web search and fetch tools to check facts.

Every agent, hook and script is described in [How devcrew works](docs/HOW-IT-WORKS.md).

## Development

```bash
python3 -m pytest -q                                   # hook script tests
claude plugin validate . --profile directory --strict  # the plugin directory's checks
claude --plugin-dir .                                  # try the plugin from this checkout
```

The graphics in `assets/` come from the SVG files in `assets/src/`.

## License

MIT
