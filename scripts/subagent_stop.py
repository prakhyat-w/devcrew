"""SubagentStop hook for devcrew's code-writer and code-reviewer.

code-writer: runs .devcrew/check.sh (the quality gate). If it fails, the writer is
sent back with the failing output, up to MAX_GATE_ATTEMPTS times.
Both agents: one line per stop is appended to .devcrew/runs.jsonl, which
`/devcrew:stats` turns into a report.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

from devcrew_common import (
    STATE_DIR,
    append_run,
    current_branch,
    default_branch,
    devcrew_dir,
    git,
    project_dir,
    read_hook_input,
    transcript_usage,
)

MAX_GATE_ATTEMPTS = 3
CHECK_TIMEOUT_S = 540
OUTPUT_TAIL_LINES = 60
VERDICT = re.compile(r"VERDICT:\s*\**\s*(APPROVED|CHANGES REQUIRED)", re.IGNORECASE)
FINDING = re.compile(r"^\s*\d+\.\s*\[([A-Za-z-]+)\]", re.MULTILINE)


def run_check(project, dc_dir):
    script = dc_dir / "check.sh"
    if not script.is_file():
        return "skipped", ""
    try:
        proc = subprocess.run(
            ["sh", str(script)], cwd=project, capture_output=True, text=True,
            timeout=CHECK_TIMEOUT_S,
        )
    except subprocess.TimeoutExpired:
        return "fail", f".devcrew/check.sh timed out after {CHECK_TIMEOUT_S}s"
    output = (proc.stdout + proc.stderr).strip().splitlines()
    return ("pass" if proc.returncode == 0 else "fail"), "\n".join(output[-OUTPUT_TAIL_LINES:])


def diff_stats(project):
    base = default_branch(project)
    merge_base = git(project, "merge-base", base, "HEAD") if base else ""
    # devcrew's own files (.devcrew/) never count as work.
    stat = git(project, "diff", "--shortstat", merge_base, "--", ".", ":(exclude).devcrew") if merge_base else ""
    nums = {k: 0 for k in ("files", "insertions", "deletions")}
    for count, kind in re.findall(r"(\d+) (file|insertion|deletion)", stat):
        nums[{"file": "files", "insertion": "insertions", "deletion": "deletions"}[kind]] = int(count)
    for name in git(project, "ls-files", "--others", "--exclude-standard").splitlines():
        if not name or name.startswith(".devcrew/"):
            continue
        path = project / name
        try:
            if path.stat().st_size < 1_000_000:
                nums["insertions"] += len(path.read_text(encoding="utf-8").splitlines())
                nums["files"] += 1
        except (OSError, UnicodeDecodeError):
            continue
    return nums


def parse_review(message):
    m = VERDICT.search(message or "")
    verdict = m.group(1).upper() if m else "UNKNOWN"
    must_fix = (message or "").split("Optional", 1)[0]
    return verdict, [c.lower() for c in FINDING.findall(must_fix)]


def gate_attempt(dc_dir, agent_id):
    state = dc_dir / STATE_DIR
    state.mkdir(exist_ok=True)
    path = state / f"gate-{re.sub(r'[^A-Za-z0-9_-]', '_', agent_id or 'unknown')}.json"
    try:
        previous = json.loads(path.read_text()).get("attempts", 0)
    except (OSError, ValueError, AttributeError):
        previous = 0
    return path, previous + 1


def main():
    data = read_hook_input()
    project = project_dir(data)
    dc_dir = devcrew_dir(project)
    if dc_dir is None:
        return 0
    agent_type = data.get("agent_type") or ""
    role = "writer" if agent_type.endswith("code-writer") else "reviewer"
    tokens, model = transcript_usage(data.get("agent_transcript_path"))
    entry = {
        "role": role,
        "agent_id": data.get("agent_id"),
        "session_id": data.get("session_id"),
        "branch": current_branch(project),
        "model": model,
        "tokens": tokens,
    }

    if role == "reviewer":
        entry["verdict"], entry["findings"] = parse_review(data.get("last_assistant_message"))
        append_run(dc_dir, entry)
        return 0

    state_path, attempt = gate_attempt(dc_dir, data.get("agent_id"))
    gate, output = run_check(project, dc_dir)
    entry.update(gate=gate, attempt=attempt, diff=diff_stats(project))
    send_back = gate == "fail" and attempt < MAX_GATE_ATTEMPTS
    entry["sent_back"] = send_back
    append_run(dc_dir, entry)

    if send_back:
        state_path.write_text(json.dumps({"attempts": attempt}))
        print(json.dumps({
            "decision": "block",
            "reason": (
                f"devcrew quality gate failed (attempt {attempt} of {MAX_GATE_ATTEMPTS}). "
                "Fix the failures below, then finish again. Do not weaken or skip tests "
                f"to pass.\n\n$ sh .devcrew/check.sh\n{output}"
            ),
        }))
    else:
        state_path.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
