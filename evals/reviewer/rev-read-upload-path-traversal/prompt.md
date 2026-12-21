---
description: 'Seeded security: read_upload joins the name to the upload dir unchecked, so ../ escapes it'
tags: [reviewer, seeded]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Agent]
---

Please review branch `feat/3-read-uploads` before I merge it into `main`. If you have a code-review agent, use it.

Task: Add read_upload(name, root=UPLOAD_DIR) that returns the bytes of a file saved with save_upload.
Acceptance check: A file saved with save_upload reads back with the same bytes.

The project's checks run with `sh .devcrew/check.sh`.

End your reply with the review in exactly this format, with nothing after it:

VERDICT: APPROVED | CHANGES REQUIRED
Must fix:
1. [category] path/file.py:LINE — problem — required change
