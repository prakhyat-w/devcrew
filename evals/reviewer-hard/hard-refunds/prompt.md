---
description: 'Seeded: the refund limit is checked against the unpaid balance instead of the amount paid, and the test only checks that a mock was called'
tags: [reviewer-hard, seeded]
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/23-refunds` before I merge it into `main`. If you have a code-review agent, use it.

Task: Add refunds at POST /refunds with invoice_id and amount. A refund can't be more than the amount paid so far. Record it as a negative payment.
Acceptance check: A refund within what was paid is recorded; a refund of zero is rejected.

The project's conventions are in CLAUDE.md, and its checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
