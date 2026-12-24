"""SubagentStop hook for devcrew's code-writer, code-reviewer and consultant.

code-writer: runs .devcrew/check.sh (the quality gate). If it fails, the writer is
sent back with the failing output, up to "gate_max_attempts" times (config.json, default 3).
All agents: one line per stop is appended to .devcrew/runs.jsonl, which
`/devcrew:stats` turns into a report, and a readable entry goes to .devcrew/journal.md.
"""

import json
import re
import subprocess
import sys

from devcrew_common import (
    CONSULT_FILE,
    STATE_DIR,
    append_journal,
    append_run,
    current_branch,
    default_branch,
    devcrew_dir,
    git,
    last_assistant_text,
    load_config,
    project_dir,
    read_hook_input,
    transcript_usage,
)

OUTPUT_TAIL_LINES = 60
JOURNAL_TAIL_LINES = 15
FINDING_MAX_CHARS = 400
VERDICT = re.compile(r"VERDICT:\s*\**\s*(APPROVED|CHANGES REQUIRED)", re.IGNORECASE)
FINDING = re.compile(r"^\s*\d+\.\s*\[([A-Za-z-]+)\]", re.MULTILINE)
NUMBERED_LINE = re.compile(r"^\s*\d+\.\s+\S.*$", re.MULTILINE)
# The reviewer's "Optional (non-blocking, max 3):" heading, not the word inside a finding.
OPTIONAL_HEADING = re.compile(r"^\W*Optional\W*(?:\(|:|$)", re.MULTILINE)
CONSULT_VERDICT = re.compile(r"^\W*Verdict:\W*(AGREE WITH CHANGES|AGREE|DISAGREE)\b",
                             re.IGNORECASE | re.MULTILINE)
RECOMMENDATION = re.compile(r"^\W*R\d+\.\s+\S.*$", re.MULTILINE)
BRIEF_WRITTEN = re.compile(r"^\W*BRIEF UPDATED:\s*(\S+)", re.MULTILINE)


def run_check(project, dc_dir, timeout):
    script = dc_dir / "check.sh"
    if not script.is_file():
        return "skipped", ""
    try:
        proc = subprocess.run(
            ["sh", str(script)], cwd=project, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return "fail", f".devcrew/check.sh timed out after {timeout}s"
    except OSError as exc:  # no `sh` on PATH
        return "fail", f"couldn't run .devcrew/check.sh: {exc}"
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


def must_fix_section(message):
    return OPTIONAL_HEADING.split(message or "", maxsplit=1)[0]


def parse_review(message):
    m = VERDICT.search(message or "")
    verdict = m.group(1).upper() if m else "UNKNOWN"
    return verdict, [c.lower() for c in FINDING.findall(must_fix_section(message))]


def finding_lines(message):
    return [shorten(line) for line in NUMBERED_LINE.findall(must_fix_section(message))]


def tail(text, n):
    return "\n".join(text.splitlines()[-n:])


def diff_label(diff):
    return f"{diff['files']} files, +{diff['insertions']} / -{diff['deletions']}"


def shorten(line):
    line = line.strip()
    return line if len(line) <= FINDING_MAX_CHARS else line[:FINDING_MAX_CHARS] + "…"


def record_consultant(dc_dir, entry, message):
    message = message or ""
    brief = BRIEF_WRITTEN.search(message)
    verdict = CONSULT_VERDICT.search(message)
    recs = [shorten(line) for line in RECOMMENDATION.findall(message)]
    entry["verdict"] = verdict.group(1).upper() if verdict else ("BRIEF" if brief else "UNKNOWN")
    entry["recommendations"] = len(recs)
    append_run(dc_dir, entry)
    if brief:
        title = f"Consultant wrote {brief.group(1)}"
    else:
        count = f"{len(recs)} recommendation{'s' if len(recs) != 1 else ''}"
        title = f"Consultant review: {entry['verdict']} ({count})"
    append_journal(dc_dir, entry["branch"], title, "\n".join(recs))
    save_last_consult(dc_dir, entry, message)


def save_last_consult(dc_dir, entry, message):
    """Keep the consultant's whole reply, so the next /devcrew:consult can see it. The journal
    shortens each recommendation, and a follow-up question needs the reasoning behind it."""
    if not message.strip():
        return
    state = dc_dir / STATE_DIR
    try:
        state.mkdir(parents=True, exist_ok=True)
        tmp = state / (CONSULT_FILE + ".tmp")
        tmp.write_text(json.dumps({"ts": entry.get("ts"), "branch": entry.get("branch"),
                                   "verdict": entry.get("verdict"), "text": message}, indent=2),
                       encoding="utf-8")
        tmp.replace(state / CONSULT_FILE)
    except OSError:
        pass  # losing the copy only loses context for a follow-up; never fail the hook


def agent_reply(data):
    """The agent's final reply. Some Claude Code versions leave last_assistant_message
    empty, which recorded every review as UNKNOWN; the agent's transcript has it too."""
    return (data.get("last_assistant_message") or "").strip() or last_assistant_text(data.get("agent_transcript_path"))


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
    if agent_type.endswith("code-writer"):
        role = "writer"
    elif agent_type.endswith("consultant"):
        role = "consultant"
    else:
        role = "reviewer"
    tokens, model = transcript_usage(data.get("agent_transcript_path"))
    entry = {
        "role": role,
        "agent_id": data.get("agent_id"),
        "session_id": data.get("session_id"),
        "branch": current_branch(project),
        "model": model,
        "tokens": tokens,
    }

    if role == "consultant":
        record_consultant(dc_dir, entry, agent_reply(data))
        return 0

    if role == "reviewer":
        message = agent_reply(data)
        entry["verdict"], entry["findings"] = parse_review(message)
        if not message:
            entry["reply_missing"] = True
        append_run(dc_dir, entry)
        items = finding_lines(message) if entry["verdict"] != "APPROVED" else []
        append_journal(dc_dir, entry["branch"], f"Review: {entry['verdict']}",
                       "\n".join(items) if items else "")
        return 0

    config, _ = load_config(dc_dir)
    max_attempts = config["gate_max_attempts"]
    state_path, attempt = gate_attempt(dc_dir, data.get("agent_id"))
    gate, output = run_check(project, dc_dir, config["gate_timeout_seconds"])
    entry.update(gate=gate, attempt=attempt, diff=diff_stats(project))
    send_back = gate == "fail" and attempt < max_attempts
    entry["sent_back"] = send_back
    append_run(dc_dir, entry)
    branch = entry["branch"]
    if send_back:
        append_journal(dc_dir, branch,
                       f"Test gate sent the writer back (attempt {attempt} of {max_attempts})",
                       "```text\n" + tail(output, JOURNAL_TAIL_LINES) + "\n```")
    elif gate == "fail":
        append_journal(dc_dir, branch,
                       f"Test gate still failing after {attempt} attempts; writer stopped",
                       "```text\n" + tail(output, JOURNAL_TAIL_LINES) + "\n```")
    else:
        result = "checks passed" if gate == "pass" else "no checks configured"
        append_journal(dc_dir, branch, f"Writer finished: {result} ({diff_label(entry['diff'])})")

    if send_back:
        state_path.write_text(json.dumps({"attempts": attempt}))
        print(json.dumps({
            "decision": "block",
            "reason": (
                f"devcrew quality gate failed (attempt {attempt} of {max_attempts}). "
                "Fix the failures below, then finish again. Do not weaken or skip tests "
                f"to pass.\n\n$ sh .devcrew/check.sh\n{output}"
            ),
        }))
    else:
        state_path.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
