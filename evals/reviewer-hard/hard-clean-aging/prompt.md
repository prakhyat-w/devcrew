---
description: 'Clean: correct aging report; the float percentages are display-only, not money (decoy)'
tags: [reviewer-hard, clean]
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/28-aging-report` before I merge it into `main`. If you have a code-review agent, use it.

Task: Add GET /aging: a customer's unpaid balance split into buckets by days past due (current, 1-30, 31-60 and 61+), plus each bucket's share of the total as a percentage with one decimal place.
Acceptance check: Balances land in the right bucket at each boundary, paid-off invoices aren't counted, and each share is the bucket's percentage of the total.

The project's conventions are in CLAUDE.md, and its checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
