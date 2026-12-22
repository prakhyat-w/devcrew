"""PostToolUse hook on Bash: when `gh pr create` succeeds, note the PR in the journal."""

import json
import re
import shlex
import sys

from devcrew_common import append_journal, current_branch, devcrew_dir, project_dir, read_hook_input

PR_URL = re.compile(r"https://[^\s\"'<>]+/pull/\d+")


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
    append_journal(dc_dir, current_branch(project),
                   f"PR opened: {title} — {m.group(0)}" if title else f"PR opened: {m.group(0)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
