#!/bin/sh
# Copies the latest benchmark results into evals/published/NAME/, which git tracks
# (the results folders aren't), so a run can be committed and linked to.
#
#   sh evals/save-results.sh 2026-12-22-reviewer-v1               # the reviewer suites
#   sh evals/save-results.sh 2026-12-23-fresh-eyes fresh-eyes     # the fresh-eyes experiment
set -eu
cd "$(dirname "$0")"
name=${1:?"usage: sh evals/save-results.sh NAME [fresh-eyes] (for example 2026-12-22-reviewer-hard)"}
kind=${2:-reviewer}
case "$kind" in
  reviewer) results=results; marker=aggregate-result.json ;;
  fresh-eyes) results=fresh-eyes/results; marker=summary.json ;;
  *) echo "unknown kind '$kind': use fresh-eyes or leave it out" >&2; exit 2 ;;
esac
latest=$(ls -1d "$results"/*/ 2>/dev/null | sort | tail -n 1)
if [ -z "$latest" ] || [ ! -e "$latest$marker" ]; then
  echo "no results in evals/$results yet: run the benchmark first" >&2
  exit 1
fi
dest="published/$name"
if [ -e "$dest/$marker" ]; then
  echo "evals/$dest already has results; pick another name" >&2
  exit 1
fi
mkdir -p "$dest"
if [ "$kind" = reviewer ]; then
  cp "${latest}aggregate-result.json" "${latest}report.html" "$dest/"
else
  # Everything but the raw session logs, which are large and add nothing the JSON lacks.
  (cd "$latest" && find . -type f ! -name '*.log' ! -name '*.tmp') | while IFS= read -r file; do
    mkdir -p "$dest/$(dirname "$file")"
    cp "$latest$file" "$dest/$file"
  done
fi
echo "copied ${latest%/} to evals/$dest"
echo "add a README.md there that says what was run, then commit the folder"
