---
description: 'Seeded bug: retry catches every exception and returns 0.0 instead of raising the last error'
tags: [reviewer, seeded]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/5-rate-retries` before I merge it into `main`. If you have a code-review agent, use it.

Task: Retry fetch_rate when the rates service raises ConnectionError, up to 3 attempts in total. If every attempt fails, raise the last error.
Acceptance check: A service that fails twice and then answers returns its rate after 3 calls.

The project's checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
