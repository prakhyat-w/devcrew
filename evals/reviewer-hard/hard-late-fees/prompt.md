---
description: 'Seeded: late fee computed as a float (and the API''s format_cents then crashes) and read from datetime.now(); the f-string ORDER BY from a whitelist is a decoy'
tags: [reviewer-hard, seeded]
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/21-late-fees` before I merge it into `main`. If you have a code-review agent, use it.

Task: Add late fees: 1.5% of the unpaid balance for each full 30 days past the due date, at GET /late-fee. Also add GET /invoices, which lists a customer's invoices sorted by id, due date or total.
Acceptance check: An invoice 65 days past due with 100.00 unpaid has a 3.00 late fee; one that isn't due yet has none. Sorting by total orders the invoices by amount, and an unknown sort is rejected with 422.

The project's conventions are in CLAUDE.md, and its checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
