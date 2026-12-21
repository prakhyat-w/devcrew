---
name: stats
description: Report how the devcrew team performed in this repo (review rounds, first-pass approval rate, reviewer findings by category, test-gate send-backs, lines changed, tokens per agent). Use when the user asks how the agents are doing or wants numbers for a write-up.
---

1. Run `sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" stats.py --project .` and show the report as it prints.
2. If the user wants to keep or share it, run it again with `--out docs/devcrew-stats.md`.
3. After the report, add at most three sentences on what stands out, such as the most common finding category or the task that took the most rounds. Don't restate the numbers, and don't speculate past what the log shows.
