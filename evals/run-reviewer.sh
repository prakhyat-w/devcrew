#!/bin/sh
# Runs devcrew's reviewer benchmark: every case with devcrew loaded and again without it.
# Needs Claude Code 2.1.295 or later, and on Linux or WSL2 the sandbox tools
# (sudo apt install bubblewrap socat). Each run uses your plan's usage.
#
#   sh evals/run-reviewer.sh                    # the 15 small cases, 1 run per case per arm
#   SUITE=reviewer-hard sh evals/run-reviewer.sh  # the 10 multi-file cases
#   RUNS=3 sh evals/run-reviewer.sh             # 3 runs each, for numbers worth publishing
#   sh evals/run-reviewer.sh --case 'rev-clean-*'
cd "$(dirname "$0")/.." || exit 1

# The eval sandbox refuses to run while ~/.docker holds symbolic links, and Docker
# Desktop's WSL integration creates some. No case uses Docker, so move the folder
# aside and put it back when this script exits, including after Ctrl+C.
docker_dir="$HOME/.docker"
aside="$HOME/.docker-devcrew-eval-aside"
if [ -e "$aside" ]; then
  echo "devcrew: $aside is left over from an earlier run. Move it back first: mv \"$aside\" \"$docker_dir\"" >&2
  exit 1
fi
if [ -d "$docker_dir" ] && [ -n "$(find "$docker_dir/" -mindepth 1 -type l 2>/dev/null | head -n 1)" ]; then
  mv "$docker_dir" "$aside" || exit 1
  restore() {
    if [ -e "$docker_dir" ]; then  # recreated during the run: don't move the original inside it
      echo "devcrew: something recreated ~/.docker during the run. Your original is at $aside; compare the two and move it back yourself." >&2
    else
      mv "$aside" "$docker_dir" && echo "devcrew: put ~/.docker back" >&2
    fi
  }
  trap restore EXIT
  trap 'exit 130' INT TERM
  echo "devcrew: moved ~/.docker aside for the run (it holds symbolic links the sandbox refuses); it goes back when the run ends" >&2
fi

claude plugin eval . --tag "${SUITE:-reviewer}" --scaffold \
  --model "${MODEL:-opus}" --runs "${RUNS:-1}" --threshold 0 \
  --allow-tools "Bash(git diff*)" "Bash(git log*)" "Bash(git show*)" "Bash(git status*)" \
    "Bash(sh .devcrew/check.sh)" \
  "$@"
