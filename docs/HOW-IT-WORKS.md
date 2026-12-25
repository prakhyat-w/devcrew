# How devcrew works

The [README](../README.md) covers what the crew does. This page covers what's in the plugin and how to change it.

## What's in the plugin

| Component | Crew role | What it does |
|---|---|---|
| `agents/coordinator.md` (Opus) | The Planner | Plans, creates branches, delegates, runs the review loop, opens pull requests and reports. Never writes application code. |
| `agents/code-writer.md` (Sonnet) | The Hands | Implements one task with the smallest change that meets the acceptance check, plus tests. Never commits. |
| `agents/code-reviewer.md` (Opus, high effort) | The Inspector | Reviews the diff against the default branch and runs the checks, without editing anything. Returns `APPROVED` or a tagged must-fix list. |
| `agents/consultant.md` (Opus, high effort) | The Fixer | Your second opinion. Reads only inside the project, writes only the brief, can search the web, never talks to the Planner. Only you start it. |
| `hooks/` + `scripts/guard.py` | | Blocks force-pushes, pushes to protected branches, merging pull requests (with `gh pr merge` or the API), reading `.env` files and edits to `.devcrew/config.json`, and keeps the Fixer read-only and the Inspector off the branch. |
| `hooks/` + `scripts/subagent_stop.py` | | Runs the test gate when the Hands finish, and logs every writer, reviewer and consultant run. Keeps the Fixer's last full reply for its next run. |
| `hooks/` + `scripts/session_usage.py` | | Logs the Planner's token usage. |
| `hooks/` + `scripts/capture_message.py` | | Saves the Planner's last three replies for the Fixer. |
| `hooks/` + `scripts/pr_log.py` | | Adds each pull request to the journal, and flags one opened without an approved review. |
| `scripts/consult_context.py` | | Gathers what the Fixer sees: the Planner's replies, its own last review, the repository's state and open pull requests. |
| `scripts/run.sh` | | Finds Python for every hook and skill, on Linux, macOS and Windows. |

## What the guard checks

Before every Bash, Read, Grep, Glob, Write, Edit, WebFetch and Agent tool call, `scripts/guard.py` checks the command, file path, URL or agent model. It blocks:

- force-pushes and pushes to `main`, `master`, the default branch and any `protected_branches`
- merging pull requests, with `gh` or GitHub's API
- reading `.env` files, overwriting or staging one, and a recursive `grep` that would print one
- changing `.devcrew/config.json` or deleting `.devcrew/`
- starting the Hands or the Inspector on a model other than the one `models` sets, or on any model the Planner picks itself when it sets none

It looks inside `bash -c`, `eval`, `$(...)`, `find -exec`, wrappers like `sudo` and `xargs`, and heredocs fed to a shell, and ignores text that doesn't run, such as comments, commit messages and PR bodies.

For the Fixer it also blocks every write except the brief, every command outside a short read-only list, shell variables, reads outside the project, and fetching URLs with a query string or a long path. For the Inspector it blocks git commands that change the branch, and deleting, moving or editing files in the project.

## The test gate

`.devcrew/check.sh` is a plain shell script. A non-zero exit fails the gate:

```sh
#!/usr/bin/env sh
set -e
pytest -q
ruff check .
mypy src
```

The Planner's first task in a new repository fills this in. Until then the gate passes with a reminder.

## Customize

- **Settings:** see [Settings](../README.md#settings) in the README.
- **Models:** set `models` in `.devcrew/config.json`; see [Picking the models](../README.md#picking-the-models).
- **Effort:** edit `effort` in the frontmatter of `agents/*.md` in a copy of the plugin. An update replaces the installed files.
- **Use the Planner only some of the time:** remove `"agent"` from `.claude/settings.json`, and mention `@agent-devcrew:coordinator` when you want it.
