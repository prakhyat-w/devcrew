#!/usr/bin/env sh
# devcrew quality gate. Runs every time code-writer finishes a task.
# A non-zero exit sends the writer back with this script's output (up to 3 times).
# Replace the placeholder below with your project's real checks, for example:
#   npm test && npm run lint && npx tsc --noEmit
#   pytest -q && ruff check . && mypy .
set -e

echo "devcrew: no checks configured yet. Edit .devcrew/check.sh."
exit 0
