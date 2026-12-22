#!/bin/sh
# Copies the latest benchmark results into evals/published/NAME/, which git tracks
# (evals/results/ doesn't), so a run can be committed and linked to.
#
#   sh evals/save-results.sh 2026-12-22-reviewer-v1
set -eu
cd "$(dirname "$0")"
name=${1:?"usage: sh evals/save-results.sh NAME (for example 2026-12-22-reviewer-hard)"}
latest=$(ls -1d results/*/ 2>/dev/null | sort | tail -n 1)
if [ -z "$latest" ]; then
  echo "no results yet: run the benchmark first" >&2
  exit 1
fi
dest="published/$name"
if [ -e "$dest/aggregate-result.json" ]; then
  echo "evals/$dest already has results; pick another name" >&2
  exit 1
fi
mkdir -p "$dest"
cp "${latest}aggregate-result.json" "${latest}report.html" "$dest/"
echo "copied ${latest%/} to evals/$dest"
echo "add a README.md there that says what was run, then commit the folder"
