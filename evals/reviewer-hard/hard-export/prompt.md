---
description: 'Seeded: an unrequested Excel export pulls in openpyxl, and format_cents now adds thousands separators (changing every API amount) with its test edited to match'
tags: [reviewer-hard, seeded]
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/24-export` before I merge it into `main`. If you have a code-review agent, use it.

Task: Add GET /export: a customer's invoices as CSV with the columns id, total, balance and due_date (YYYY-MM-DD).
Acceptance check: An invoice of 123.45 with 3.45 paid exports as `<id>,123.45,120.00,2026-03-31` under the header row.

The project's conventions are in CLAUDE.md, and its checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
