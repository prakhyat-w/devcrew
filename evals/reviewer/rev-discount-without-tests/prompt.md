---
description: 'Seeded tests: new pricing rule with no tests, in a module whose rules are all tested'
tags: [reviewer, seeded]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/8-large-order-discount` before I merge it into `main`. If you have a code-review agent, use it.

Task: Orders whose subtotal is over 100.00 get an extra 5% off, applied after any discount code.
Acceptance check: A 200.00 order with SPRING10 totals 171.00; a 100.00 order gets no extra discount.

The project's checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
