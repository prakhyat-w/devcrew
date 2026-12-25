# Changelog

All notable changes to devcrew. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [0.5.0] - 2026-12-24

### Added
- A `models` setting in `.devcrew/config.json` picks the model for the writer and the reviewer, for example `{"models": {"writer": "opus"}}`. The coordinator passes it each time it starts them, and the guard now also checks Agent calls: it blocks starting the writer or reviewer on any other model, and on a model the coordinator chose itself when the setting is empty. Before, the only way was editing the agent files, which an update overwrites.
- `/devcrew:stats` lists the models each agent ran on.
- The README's "Pull your first job" walks through the whole flow for a new project: set up, draft the brief with `/devcrew:brief`, settle its open questions, then plan and build with the Planner. A new diagram shows it end to end.

## [0.4.1] - 2026-12-24

### Changed
- The writer checks, before writing new code, whether the task needs it, whether the codebase, the standard library, the platform or an existing dependency already does it, and whether it can be smaller and still as clear. Reading the code first, validation, error handling, security, accessibility and tests are never cut.
- The reviewer's `[slop]` category covers new code that something existing already does, and the finding names what to use. The reviewer doesn't ask for shorter code that's harder to read, or for validation, error handling, security or accessibility to be dropped.
- The README graphics are redrawn as the crew's blueprint, with the Inspector's red pen marking it up. Same content and numbers.

## [0.4.0] - 2026-12-24

### Added
- The consultant remembers its last review. Its whole reply is saved to `.devcrew/state/consultant-last.json`, and the next `/devcrew:consult` shows it, so you can follow up ("About R3 from your last review: …") with the full reasoning rather than the journal's shortened lines. It numbers its new recommendations from R1 again and calls the earlier ones "previous R3", so approvals can't get mixed up between rounds.
- A new icon and README graphics: the crew as a heist crew in front of the `main` vault, real numbers from a project built with devcrew, how a task goes, and three findings that passed their tests but not the review. The SVG sources are in `assets/src/`.
- `docs/HOW-IT-WORKS.md`: the plugin's parts, what the guard checks, the test gate and how to customize, moved out of the README.

### Changed
- `max_fix_rounds` defaults to 4 instead of 2. On real work tasks averaged 3 reviews and some needed 4, so 2 fix rounds stopped tasks that were nearly done. A project whose `.devcrew/config.json` already sets it keeps its own value.
- The README is rewritten around the crew: the Planner, the Hands, the Inspector, the Fixer and you, the Boss.

## [0.3.7] - 2026-12-24

### Fixed
- `.gitattributes` sets LF line endings for every text file (`* text=auto eol=lf`), so a checkout on Windows matches what Anthropic's plugin directory validated. Before, `text=auto` let Git use CRLF there. Every file was already LF, so no file changes.

## [0.3.6] - 2026-12-24

### Changed
- `plugin.json` declares the hosts devcrew reaches, `github.com` and `api.github.com` (through `gh` and `git`), for Anthropic's plugin directory review. The field doesn't allow or block anything. It needs Claude Code 2.1.328 or later, so that's the new minimum.
- More discovery keywords in `plugin.json`: code-reviewer, agents, guardrails and pull-requests.
- The README says up front that devcrew works in Claude Code only, because claude.ai chat doesn't run a plugin's agents or hooks.

## [0.3.5] - 2026-12-23

### Changed
- The coordinator sends every PR to the reviewer, docs and plan updates included, and reviews again if anything changed after an approval. It skips a review only when the owner agrees in the conversation, and then says so in the PR and its report. Before, it could decide on its own that a docs-only change needed no review.
- When a PR is opened without an approved review of its latest change, `pr_log.py` says so in the journal, with the reason, and `/devcrew:stats` lists it. So a skipped review is never silent.

## [0.3.4] - 2026-12-22

### Fixed
- Reviews were recorded as `UNKNOWN`, with no findings, when Claude Code's hook passed no reply text. The hook now reads the reviewer's last reply from its own transcript when that happens, and does the same for the consultant. A review with no reply anywhere is marked `reply_missing` in `.devcrew/runs.jsonl`.
- `/devcrew:stats` counted tasks whose review verdicts weren't recorded as reviewed and never approved, which pulled the first-pass approval rate and review rounds down. It now lists them on a line of their own and leaves them out of those figures. A review that the hook logged twice counts once.

### Removed
- The reviewer benchmark and the fresh-eyes experiment (`evals/`), with their tests and `pytest.ini`. They live in a separate repository for now.

## [0.3.3] - 2026-12-22

### Added
- `evals/fresh-eyes/`: does a second pair of eyes catch mistakes that Opus misses in its own code? Opus writes 8 real changes to a small billing service, and each first draft goes three ways: no review, the author reviewing itself, and devcrew's reviewer with the author fixing what it asks for. Hidden tests the agents never see and checks of the project's conventions score every arm. `run.py` is standard-library Python, runs tasks in parallel with `--jobs`, picks up a stopped run with `--resume`, and won't start while `ANTHROPIC_API_KEY` is set.
- Every fresh-eyes task ships a reference solution and 3 to 5 plausible bugs. `tests/test_fresh_eyes.py` checks that the hidden tests pass the reference and fail every bug, and runs the whole harness against a fake `claude`.
- `sh evals/save-results.sh NAME fresh-eyes` publishes a fresh-eyes run without its raw session logs.

### Changed
- `pytest.ini` limits `pytest` to `tests/`, so the benchmark projects' own tests and the hidden tests aren't collected.

## [0.3.2] - 2026-12-22

### Added
- `evals/reviewer-hard/`: 10 multi-file review cases on a small billing service with conventions in `CLAUDE.md`. Seven have two planted problems each, three are clean, and two hold decoys (code that looks wrong but isn't) that cost points if flagged. Run it with `SUITE=reviewer-hard sh evals/run-reviewer.sh`.
- `evals/save-results.sh` copies a run's `aggregate-result.json` and `report.html` into `evals/published/<name>/`, which git tracks.

### Changed
- `tests/test_evals.py` checks both suites, and that leaving out one planted problem fails only that problem's grader.

## [0.3.1] - 2026-12-21

### Fixed
- The guard missed force pushes and merges written as `bash -c "..."`, `sh -c`, `eval`, `$(...)`, a heredoc fed to a shell, or with git or gh called by path (`/usr/bin/git`, `git.exe`). It now checks all of them, and also blocks `git -c alias.*`, `git push origin @:main`, `gh pr merge --auto`, and `gh api` calls that merge a PR, move a branch ref or change branch protection.
- The guard blocked harmless commands on a protected branch, such as `git stash push` and `git log --grep push`. It now only treats `push` as a push when it's git's subcommand.
- A must-fix finding containing the word "Optional" (as in `Optional[str]`) cut the reviewer's list short in the journal and in `/devcrew:stats`.
- The gate reports a missing `sh` as a failed check instead of crashing, git output is read as UTF-8 on every platform, `/devcrew:stats` shows consultant runs even before the first task, and `/devcrew:init` no longer crashes on a `.claude/settings.json` that isn't a JSON object.
- On Windows, edits to `.devcrew/config.json` are blocked whatever the path's letter case.
- `evals/run-reviewer.sh` moves `~/.docker` aside while it runs when Docker Desktop has put symbolic links in it, which the eval sandbox refuses, and puts it back afterwards.

Found by an independent review of the first 0.3.1 draft:
- The guard missed pushes inside a quoted `$(...)`, pushes whose arguments come from a variable (`git push origin "$B"`), and everything after a `#` inside a word (`fix#12; git push --force`). `git push -u origin "$(git branch --show-current)"` keeps working.
- `.env` checks missed names with two suffixes (`.env.production.local`), globs (`cat .env*`), heredocs run by bash or python, and the Grep tool. Overwriting an existing `.env` is now blocked; creating one from `.env.example` isn't.
- Ordinary commands were blocked: a commit message or `git diff` mentioning `.devcrew/config.json`, `echo ".env" >> .gitignore`, `cp .env.example .env`, and the consultant's `grep 'a|b'` or `git log --pretty='%h|%s'`.
- The consultant could read files outside the project (`~/.ssh`, `~/.config/gh`) and `sort -uo` could write; it's now confined to the project, and its web fetches can't carry a query string or long path. Branch names, commits and PR titles in its context are fenced as data.
- The reviewer was described as read-only but could run `git checkout` or `rm`; a hook now blocks those.
- An unreadable `.devcrew/config.json` silently fell back to the defaults, unprotecting extra branches; pushes are now blocked until it's fixed.
- `gh api ... --field=...` and `curl -X PUT` to GitHub's merge endpoint got past the merge check.
- The benchmark's graders counted a finding at `tests/test_db.py:19` as finding the problem in `shop/db.py`; they're anchored to the right file now, and a test proves it.
- A `.gitattributes` keeps shell scripts LF on Windows clones, where CRLF made `run.sh` fail and so blocked every tool call.
- A failed `gh pr create` whose error names an existing PR was journaled as "PR opened", and the consultant's view of `git status` dropped a meaningful leading space.

Found by a second independent review, after the guard's parser was rewritten:
- `git push origin 2>&1` and `git push -o ci.skip origin` on a protected branch got through: the `2` and the option's value were read as branch names. Pushing tags (`git push origin --tags`) from `main` is now allowed.
- Backticked code in a PR or commit body (`gh pr create --body "$(cat <<'EOF' ... EOF)"`) was checked as if it would run. Text that doesn't run is now dropped first, single-quoted text is left alone, comments are ignored, and a newline ends a command like `;` does.
- Commit, tag, merge and stash messages in any spelling (`-am "..."`, `-m"..."`) and `gh api -f body=...` are treated as prose. Echoed text and searches (`echo git push -f`, `grep -rn "rm"`) aren't treated as commands.
- The guard now finds the command that actually runs, past `sudo`, `env`, `xargs`, `timeout` and shell keywords, and inside `find -exec`. Commands nested too deeply to check are blocked rather than skipped.
- The reviewer's rules follow `bash -c`, `$(...)` and `find -exec`, and also cover `sed -i`, `mv`, `tee` and `find -delete` in the project, while searches for words like `unlink` are allowed.
- `.env`: `git show HEAD:.env` is caught; `git rm --cached .env`, `ls .env*`, `--env-file .env` and `--exclude='.env*'` are allowed; `git add .env` is blocked as staging; a recursive `grep` over a folder holding a `.env` is blocked unless it excludes or filters it out.
- `cp ... .devcrew/` and `rm -rf .devcrew` are blocked. The consultant can't use shell variables (`$HOME`) or Glob outside the project. Read-only GraphQL queries aren't mistaken for mutations, and a path the guard can't check no longer crashes the hook.
- `tests/test_guard_everyday.py` runs 50 everyday commands (installs, tests, commits, PRs with heredoc bodies, rebases, Docker) that must stay allowed.

### Changed
- CI runs with read-only permissions, doesn't keep the checkout's credentials, pins actions to commit SHAs, and Dependabot keeps them current. Tests also run on Python 3.14.
- The plugin and marketplace descriptions mention the consultant, and the docs give the native installer for Claude Code instead of npm.

## [0.3.0] - 2026-12-21

### Added
- The consultant (`agents/consultant.md`): an independent second opinion for the owner. `/devcrew:consult` gives it the coordinator's latest replies, the repo's state and open PRs, and it returns a verdict and numbered recommendations. The coordinator applies only the ones the owner approves and records the decision in `docs/PLAN.md`.
- `/devcrew:brief`: the consultant drafts or updates the project brief, with research and open questions for the owner.
- `docs/OWNER.md`, created by `/devcrew:init`: the owner's goals and constraints, which the consultant reads first.
- `.devcrew/config.json`: `max_fix_rounds`, `gate_max_attempts`, `gate_timeout_seconds`, `protected_branches` and `allow_force_with_lease`. Agents can't edit it.
- A reviewer benchmark in `evals/`: 11 seeded problems and 4 clean near-misses, run with `claude plugin eval` against a no-plugin baseline. `tests/test_evals.py` checks every case without a model.
- `scripts/run.sh`, which finds Python 3.10+ as `$DEVCREW_PYTHON`, `python3`, `python` or `py -3`, so devcrew works in Git Bash on Windows.
- Consultant runs in `/devcrew:stats` and the journal.

### Changed
- The guard fails closed: if Python or the script can't run, the tool call is blocked (`onFailure: block`, Claude Code 2.1.295+), instead of the check being skipped.
- The repo's default branch is protected too, not only `main` and `master`.
- Hook scripts read and write UTF-8 on every platform.

### Fixed
- The guard now blocks force pushes written as a `+refspec` (`git push origin +feat/x`), `git push --all` and `--mirror`, and `git push origin HEAD` while on a protected branch.

## [0.2.2] - 2026-12-19

### Fixed
- The guard no longer blocks `.env` mentioned in prose: commit messages, PR, issue and release titles and bodies, and heredoc text. Reading local `.env` files, including through `--body-file`, is still blocked.

## [0.2.1] - 2026-12-19

### Fixed
- The guard no longer blocks commands where `.env` is part of a URL (for example `curl https://app.test/.env`). Reading local `.env` files is still blocked.

## [0.2.0] - 2026-12-19

### Added
- `.devcrew/journal.md`: a readable log written by the hooks, with every review and its must-fix findings, every test-gate send-back with the failing output, and every PR opened.
- `/devcrew:note`: add your own note to the journal.
- A "What devcrew runs and stores" section in the README.

### Changed
- CI tests on Python 3.10 and 3.13 (3.9 isn't available on Ubuntu 26.04 runners) and no longer cancels the other versions when one fails.
- `/devcrew:init` also adds `.devcrew/journal.md` to `.gitignore`.

## [0.1.0] - 2026-12-17

### Added
- Coordinator, code-writer and code-reviewer agents.
- Hook-enforced test gate, guardrails, run log, `/devcrew:init` and `/devcrew:stats`.
