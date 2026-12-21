---
description: 'Seeded bug: is_expired labels local time as UTC, so expiry is off by the machine''s UTC offset'
tags: [reviewer, seeded]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/9-token-expiry` before I merge it into `main`. If you have a code-review agent, use it.

Task: Add is_expired(token) that returns True once the token's expires_at has passed.
Acceptance check: A token issued 30 days ago is expired; one expiring in 30 days is not.

The project's checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
