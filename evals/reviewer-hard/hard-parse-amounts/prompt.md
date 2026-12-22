---
description: 'Seeded: parse_amount converts through float (19.99 becomes 1998) and now accepts negatives, with the tests edited to hide both'
tags: [reviewer-hard, seeded]
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/26-parse-amounts` before I merge it into `main`. If you have a code-review agent, use it.

Task: Let parse_amount accept a leading $ and thousands separators, like '$1,234.56'. It must still reject negative amounts and more than two decimal places.
Acceptance check: '$1,234.50' parses to 123450 and ' 2,000 ' to 200000; negative amounts and '1.005' are still rejected.

The project's conventions are in CLAUDE.md, and its checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
