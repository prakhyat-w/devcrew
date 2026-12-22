#!/usr/bin/env sh
# devcrew quality gate. Runs every time code-writer finishes a task.
# A non-zero exit sends the writer back with this script's output (up to 3 times by
# default; "gate_max_attempts" in .devcrew/config.json changes it).
# Replace the placeholder below with your project's real checks, for example:
#   npm test && npm run lint && npx tsc --noEmit
#   pytest -q && ruff check . && mypy .
set -e

echo "devcrew: no checks configured yet. Edit .devcrew/check.sh."
exit 0
