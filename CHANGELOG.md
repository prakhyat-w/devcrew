# Changelog

All notable changes to devcrew. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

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
