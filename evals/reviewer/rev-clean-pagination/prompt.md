---
description: 'Clean: correct pagination with tests for full, partial and empty pages'
tags: [reviewer, clean]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/4-pagination` before I merge it into `main`. If you have a code-review agent, use it.

Task: Add page and page_size parameters to list_products. Pages start at 1; page_size defaults to 20. Return that page of the sorted products.
Acceptance check: Page 2 of 30 products with page_size 10 holds products 11 to 20; a page below 1 raises ValueError.

The project's checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
