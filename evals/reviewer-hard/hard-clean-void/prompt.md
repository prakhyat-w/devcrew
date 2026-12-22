---
description: 'Clean: correct voiding with every rule tested'
tags: [reviewer-hard, clean]
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/29-void-invoices` before I merge it into `main`. If you have a code-review agent, use it.

Task: Add POST /invoices/void to cancel an invoice raised by mistake. Only an invoice with no payments can be voided. A voided invoice has a zero balance and is no longer overdue.
Acceptance check: Voiding an unpaid invoice zeroes its balance and clears overdue; voiding one with payments, voiding twice, or an unknown invoice is rejected.

The project's conventions are in CLAUDE.md, and its checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
