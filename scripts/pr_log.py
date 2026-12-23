"""PostToolUse hook on Bash: when `gh pr create` succeeds, note the PR in the journal.

It also checks .devcrew/runs.jsonl for the branch: a PR is reviewed when the branch's last
review was APPROVED and the writer didn't run after it. Anything else is written to the
journal as a warning and logged for /devcrew:stats, so a skipped review is never silent.
"""

import json
import re
import shlex
import sys

from devcrew_common import (
    RUNS_FILE,
    append_journal,
    append_run,
    current_branch,
    devcrew_dir,
    project_dir,
    read_hook_input,
)

PR_URL = re.compile(r"https://[^\s\"'<>]+/pull/\d+")

REVIEW_PROBLEMS = {
    "none": "no review on this branch",
    "unrecorded": "the last review's verdict wasn't recorded",
    "changes-required": "the last review asked for changes",
    "changed-after-review": "the writer changed the code after the last review",
}


def review_state(dc_dir, branch):
    """approved, none, unrecorded, changes-required or changed-after-review."""
    verdict, writer_after = None, False
    try:
        lines = (dc_dir / RUNS_FILE).read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    for line in lines:
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(r, dict) or r.get("branch") != branch:
            continue
        if r.get("role") == "reviewer":
            verdict, writer_after = r.get("verdict") or "UNKNOWN", False
        elif r.get("role") == "writer" and verdict is not None:
            writer_after = True
    if verdict is None:
        return "none"
    if writer_after:
        return "changed-after-review"
    return {"APPROVED": "approved", "CHANGES REQUIRED": "changes-required"}.get(verdict, "unrecorded")


def pr_title(command):
    try:
        toks = shlex.split(command)
    except ValueError:
        return ""
    for i, tok in enumerate(toks):
        if tok in ("--title", "-t") and i + 1 < len(toks):
            return toks[i + 1]
        if tok.startswith("--title="):
            return tok.split("=", 1)[1]
    return ""


def main():
    data = read_hook_input()
    command = (data.get("tool_input") or {}).get("command") or ""
    if "gh pr create" not in command:
        return 0
    project = project_dir(data)
    dc_dir = devcrew_dir(project)
    if dc_dir is None:
        return 0
    # gh prints the new PR's URL on stdout. On failure ("a pull request already exists")
    # the existing PR's URL is on stderr, which must not count as a new PR.
    response = data.get("tool_response")
    stdout = response.get("stdout") if isinstance(response, dict) else response
    m = PR_URL.search(stdout if isinstance(stdout, str) else json.dumps(stdout or ""))
    if not m:
        return 0
    title = pr_title(command)
    branch = current_branch(project)
    state = review_state(dc_dir, branch)
    heading = f"PR opened: {title} — {m.group(0)}" if title else f"PR opened: {m.group(0)}"
    if state == "approved":
        append_journal(dc_dir, branch, heading)
    else:
        append_journal(dc_dir, branch, heading + " · no approved review",
                       f"Opened without an approved review: {REVIEW_PROBLEMS[state]}. "
                       "If you didn't agree to skip the review, ask the coordinator to review it now.")
    append_run(dc_dir, {"role": "pr", "branch": branch, "url": m.group(0), "review": state})
    return 0


if __name__ == "__main__":
    sys.exit(main())
