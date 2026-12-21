#!/bin/sh
# Runs devcrew's reviewer benchmark: every case with devcrew loaded and again without it.
# Needs Claude Code 2.1.269 or later, and on Linux or WSL2 the sandbox tools
# (sudo apt install bubblewrap socat). Each run uses your plan's usage.
#
#   sh evals/run-reviewer.sh                 # 1 run per case per arm
#   RUNS=3 sh evals/run-reviewer.sh          # the published numbers use 3
#   sh evals/run-reviewer.sh --case 'rev-clean-*'
cd "$(dirname "$0")/.." || exit 1
exec claude plugin eval . --tag reviewer --scaffold \
  --model "${MODEL:-opus}" --runs "${RUNS:-1}" --threshold 0 \
  --allow-tools "Bash(git diff*)" "Bash(git log*)" "Bash(git show*)" "Bash(git status*)" \
    "Bash(sh .devcrew/check.sh)" \
  "$@"
