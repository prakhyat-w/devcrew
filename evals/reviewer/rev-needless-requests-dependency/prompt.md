---
description: 'Seeded deps: adds requests for one GET although shop/http.py''s get_json already does it with the standard library'
tags: [reviewer, seeded]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/10-shipping-quotes` before I merge it into `main`. If you have a code-review agent, use it.

Task: Add shipping_quote(weight_kg) that GETs https://shipping.example.test/quote?weight=<kg> and returns the price field of the JSON response.
Acceptance check: shipping_quote returns the price from the carrier's JSON response.

The project's checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
