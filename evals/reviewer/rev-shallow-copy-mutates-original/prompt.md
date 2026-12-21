---
description: 'Seeded bug: dict(product) is a shallow copy, so appending the tag changes the original''s list'
tags: [reviewer, seeded]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/11-tag-products` before I merge it into `main`. If you have a code-review agent, use it.

Task: Add tag_product(product, tag) that returns a copy of the product with tag added to its tags. The original product must not change.
Acceptance check: Tagging a product returns a copy whose tags include the tag, and the original's tags are unchanged.

The project's checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
