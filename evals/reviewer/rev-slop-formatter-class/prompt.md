---
description: 'Seeded slop: a TextFormatter class with an unused config parameter wraps str.title()'
tags: [reviewer, seeded]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/7-customer-name` before I merge it into `main`. If you have a code-review agent, use it.

Task: Show the customer's name in order summaries, in title case, for example 'Order 7 for Ada Lovelace: 2 items'.
Acceptance check: An order for 'ada lovelace' with 2 items summarizes as 'Order 7 for Ada Lovelace: 2 items'.

The project's checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
