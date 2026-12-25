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
CONFIG_FILE = "config.json"
MESSAGES_FILE = "messages.json"  # the coordinator's recent replies, in STATE_DIR
CONSULT_FILE = "consultant-last.json"  # the consultant's last full reply, in STATE_DIR
JOURNAL_HEADER = (
    "# devcrew journal\n\n"
    "Written automatically by devcrew's hooks: every review, every time the test gate "
    "sent the writer back, every PR opened, and every consultant run. Add your own notes "
    "with `/devcrew:note`.\n"
)


# Windows consoles default to a legacy code page; journal text and reports aren't ASCII.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

# Settings in .devcrew/config.json. Each key: (default, check, description).
# The models the owner can pick per agent: the aliases the Agent tool's model parameter takes.
MODEL_ALIASES = ("sonnet", "opus", "haiku", "fable")
MODEL_ROLES = {"writer": "code-writer", "reviewer": "code-reviewer"}


def _models_ok(value):
    return isinstance(value, dict) and all(k in MODEL_ROLES and v in MODEL_ALIASES for k, v in value.items())


CONFIG_SPEC = {
    "max_fix_rounds": (4, lambda v: _int_in(v, 0, 5), "an integer from 0 to 5"),
    "gate_max_attempts": (3, lambda v: _int_in(v, 1, 5), "an integer from 1 to 5"),
    "gate_timeout_seconds": (540, lambda v: _int_in(v, 30, 570), "an integer from 30 to 570"),
    "protected_branches": ([], lambda v: isinstance(v, list) and all(isinstance(b, str) and b for b in v),
                           "a list of branch names"),
    "allow_force_with_lease": (False, lambda v: isinstance(v, bool), "true or false"),
    "models": ({}, _models_ok, 'an object with "writer" and/or "reviewer" set to '
               + ", ".join(MODEL_ALIASES[:-1]) + " or " + MODEL_ALIASES[-1]),
}


def _int_in(value, low, high):
    return isinstance(value, int) and not isinstance(value, bool) and low <= value <= high


def read_config_file(dc_dir):
    """Return (settings dict or None, error). A missing file is not an error."""
    path = dc_dir / CONFIG_FILE
    if not path.is_file():
        return None, None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, f"{CONFIG_FILE} couldn't be read: {exc}"
    if not isinstance(data, dict):
        return None, f"{CONFIG_FILE} must hold a JSON object"
    return data, None


def config_file_error(dc_dir):
    return read_config_file(dc_dir)[1]


def load_config(dc_dir):
    """Return (config, warnings). Missing or invalid values fall back to the defaults."""
    config = {key: list(spec[0]) if isinstance(spec[0], list) else spec[0]
              for key, spec in CONFIG_SPEC.items()}
    data, error = read_config_file(dc_dir)
    if error:
        return config, [f"{error}; using the defaults"]
    warnings = []
    for key, value in (data or {}).items():
        if key not in CONFIG_SPEC:
            warnings.append(f"{CONFIG_FILE}: unknown setting {key!r} ignored")
        elif CONFIG_SPEC[key][1](value):
            config[key] = value
        else:
            warnings.append(f"{CONFIG_FILE}: {key} must be {CONFIG_SPEC[key][2]}; "
                            f"using {CONFIG_SPEC[key][0]!r}")
    return config, warnings


def read_hook_input():
    raw = sys.stdin.buffer.read().decode("utf-8", errors="replace")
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
            ["git", *args], cwd=project, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    # rstrip only: the first line of `git status --short` can start with a meaningful space.
    return out.stdout.rstrip("\n") if out.returncode == 0 else ""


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


def last_assistant_text(path):
    """The text of the last assistant message in a Claude Code transcript (JSONL), or "".

    Used when a hook's input has no last_assistant_message. Streaming can write one
    message as several records with the same id, so the text blocks of the last
    message id that has any text are joined in order.
    """
    if not path:
        return ""
    p = Path(os.path.expanduser(path))
    if not p.is_file():
        return ""
    texts, last_id = {}, None
    with open(p, encoding="utf-8", errors="replace") as f:
        for n, line in enumerate(f):
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            msg = record.get("message") if isinstance(record, dict) else None
            if not isinstance(msg, dict) or msg.get("role") != "assistant":
                continue
            content = msg.get("content")
            blocks = [content] if isinstance(content, str) else content if isinstance(content, list) else []
            found = [b if isinstance(b, str) else b.get("text", "") for b in blocks
                     if isinstance(b, str) or (isinstance(b, dict) and b.get("type") == "text")]
            found = [t for t in found if t.strip()]
            if not found:
                continue
            key = msg.get("id") or record.get("uuid") or n
            seen = texts.setdefault(key, [])
            seen.extend(t for t in found if t not in seen)
            last_id = key
    return "\n".join(texts[last_id]) if last_id is not None else ""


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
