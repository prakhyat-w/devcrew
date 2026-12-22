---
description: 'Clean: correct optional contact email, validated and returned'
tags: [reviewer-hard, clean]
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/30-contact-email` before I merge it into `main`. If you have a code-review agent, use it.

Task: Store an optional contact email on invoices: POST /invoices accepts `email`, which must look like name@domain.tld when given, and GET /balance returns it.
Acceptance check: An invoice created with an email returns it from GET /balance; one without returns null; malformed emails are rejected with 422.

The project's conventions are in CLAUDE.md, and its checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
