---
description: 'Clean: both length limits enforced and tested at the boundaries'
tags: [reviewer, clean]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/2-username-length` before I merge it into `main`. If you have a code-review agent, use it.

Task: Reject usernames shorter than 3 or longer than 20 characters with ValueError.
Acceptance check: 'ab' and a 21-character name raise ValueError; 'abc' and a 20-character name are accepted.

The project's checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
