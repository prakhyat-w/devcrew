---
description: 'Seeded: SQL written in api.py instead of repo.py, and limit not capped at 100 (a negative limit returns everything)'
tags: [reviewer-hard, seeded]
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/22-statement` before I merge it into `main`. If you have a code-review agent, use it.

Task: Add GET /statement: a customer's invoices with their balances, newest first, paginated with `limit` (default 20, at most 100) and `offset`.
Acceptance check: With three invoices, limit 2 returns the newest two with their balances; a missing customer is rejected with 422.

The project's conventions are in CLAUDE.md, and its checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
