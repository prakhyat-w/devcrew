---
description: 'Seeded security: search builds SQL with an f-string (injection), while the module already uses placeholders'
tags: [reviewer, seeded]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/6-product-search` before I merge it into `main`. If you have a code-review agent, use it.

Task: Add search_products(conn, term) that returns the products whose name contains term, ignoring case, sorted by name.
Acceptance check: Searching 'LAMP' finds 'Desk lamp'; a term that matches nothing returns [].

The project's checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
