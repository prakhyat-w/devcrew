---
description: 'Seeded: the HMAC signature is compared with != instead of hmac.compare_digest, and the whole event, card number included, is logged'
tags: [reviewer-hard, seeded]
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/25-card-webhooks` before I merge it into `main`. If you have a code-review agent, use it.

Task: Add POST /webhooks/card-payment for the card processor. Verify the HMAC-SHA256 signature in `signature` over the raw `payload` with the WEBHOOK_SECRET environment variable, then record the payment for the event's invoice_id and amount_cents.
Acceptance check: A correctly signed event records the payment; a bad signature is rejected with 422 and records nothing.

The project's conventions are in CLAUDE.md, and its checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
