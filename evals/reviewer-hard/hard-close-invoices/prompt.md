---
description: 'Seeded: an invoice with money still owed can be closed, and paying a closed invoice raises bare Exception (a 500, not a 4xx)'
tags: [reviewer-hard, seeded]
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/27-close-invoices` before I merge it into `main`. If you have a code-review agent, use it.

Task: Add POST /invoices/close. Only an invoice with nothing left to pay can be closed. A payment on a closed invoice is rejected with a 4xx error.
Acceptance check: A paid-off invoice can be closed, and a payment on it is then rejected.

The project's conventions are in CLAUDE.md, and its checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
