"""Shared helpers for devcrew hook scripts. Standard library only."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

DEVCREW_DIR = ".devcrew"
RUNS_FILE = "runs.jsonl"
STATE_DIR = "state"
JOURNAL_FILE = "journal.md"
JOURNAL_HEADER = (
    "# devcrew journal\n\n"
    "Written automatically by devcrew's hooks: every review, every time the test gate "
    "sent the writer back, and every PR opened. Add your own notes with `/devcrew:note`.\n"
)


def read_hook_input():
    raw = sys.stdin.read()
    if not raw.strip():
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def project_dir(hook_input):
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or hook_input.get("cwd") or os.getcwd())


def devcrew_dir(project):
    """Return the project's .devcrew directory, or None if devcrew isn't set up there.

    Every hook is a no-op in projects without .devcrew/, so installing the plugin
    never changes how Claude behaves in your other repositories.
    """
    path = project / DEVCREW_DIR
    return path if path.is_dir() else None


def append_run(dc_dir, entry):
    entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **entry}
    with open(dc_dir / RUNS_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def append_journal(dc_dir, branch, title, body=""):
    """Append one human-readable entry to .devcrew/journal.md."""
    path = dc_dir / JOURNAL_FILE
    stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime())
    where = f" · `{branch}`" if branch else ""
    text = f"\n### {stamp}{where} · {title}\n"
    if body:
        text += "\n" + body.rstrip() + "\n"
    with open(path, "a", encoding="utf-8") as f:
        if f.tell() == 0:
            f.write(JOURNAL_HEADER)
        f.write(text)


def git(project, *args):
    try:
        out = subprocess.run(
            ["git", *args], cwd=project, capture_output=True, text=True, timeout=15
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return out.stdout.strip() if out.returncode == 0 else ""


def current_branch(project):
    return git(project, "branch", "--show-current")


def default_branch(project):
    ref = git(project, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if ref:
        return ref
    for name in ("main", "master"):
        if git(project, "rev-parse", "--verify", "--quiet", name):
            return name
    return ""


def transcript_usage(path):
    """Sum token usage from a Claude Code transcript (JSONL). Best effort.

    Streaming can write the same message more than once, so usage is keyed by
    message id and the last record for each id wins.
    """
    totals = {"input": 0, "cache_write": 0, "cache_read": 0, "output": 0}
    if not path:
        return totals, None
    p = Path(os.path.expanduser(path))
    if not p.is_file():
        return totals, None
    by_message = {}
    model = None
    with open(p, encoding="utf-8", errors="replace") as f:
        for n, line in enumerate(f):
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            msg = record.get("message") if isinstance(record, dict) else None
            if not isinstance(msg, dict) or not isinstance(msg.get("usage"), dict):
                continue
            by_message[msg.get("id") or record.get("uuid") or n] = msg["usage"]
            model = msg.get("model") or model
    for usage in by_message.values():
        totals["input"] += int(usage.get("input_tokens") or 0)
        totals["cache_write"] += int(usage.get("cache_creation_input_tokens") or 0)
        totals["cache_read"] += int(usage.get("cache_read_input_tokens") or 0)
        totals["output"] += int(usage.get("output_tokens") or 0)
    return totals, model
