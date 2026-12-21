# Changelog

All notable changes to devcrew. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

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
