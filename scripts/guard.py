"""PreToolUse hook: block actions that only the human should take.

Blocks, in projects that have a .devcrew/ directory:
- git push --force / -f / --force-with-lease
- pushing to main or master, including a bare `git push` while on them
- gh pr merge
- reading .env files (.env.example and similar templates are allowed). Mentions that
  aren't file references are allowed: a URL such as `curl https://app.test/.env`, a
  commit message, a PR or issue title or body, and the text of a heredoc

Exit code 2 blocks the tool call and sends the reason back to Claude.
"""

import re
import shlex
import sys
from pathlib import PurePath

from devcrew_common import current_branch, devcrew_dir, project_dir, read_hook_input

PROTECTED = {"main", "master"}
ENV_TEMPLATES = {"example", "sample", "template", "dist"}
SEGMENT_SPLIT = re.compile(r"&&|\|\||[;|\n&]")
ENV_IN_TEXT = re.compile(r"(?:^|[\s/=\"'<>`(])\.env(?:\.([A-Za-z0-9_-]+))?(?=$|[\s\"';|&)<>`])")
# A URL such as https://example.test/.env names a path on a web server, not a local file.
URL = re.compile(r"\b[A-Za-z][A-Za-z0-9+.-]*://[^\s\"'<>]*")
# Heredoc bodies are text handed to a command (often a PR body), not file names.
# The rest of the opening line, such as "> .env", is kept and still checked.
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1([^\n]*)\n.*?\n[ \t]*\2[ \t]*(?=\n|$)", re.S)
# Flags whose value is prose (a commit message, PR title or body), for these commands only.
MESSAGE_FLAGS = {
    ("git", "commit"): {"-m", "--message"},
    ("gh", "pr"): {"-t", "--title", "-b", "--body"},
    ("gh", "issue"): {"-t", "--title", "-b", "--body"},
    ("gh", "release"): {"-t", "--title", "-n", "--notes"},
}
OPERATORS = {";", "&&", "||", "|", "&", "(", ")", ";;", "|&"}


def is_secret_env(name):
    m = re.fullmatch(r"\.env(?:\.([A-Za-z0-9_-]+))?", name)
    return bool(m) and (m.group(1) or "").lower() not in ENV_TEMPLATES


def tokens_of(segment):
    try:
        return shlex.split(segment)
    except ValueError:
        return segment.split()


def check_push(args, project):
    for a in args:
        short_flags = a.startswith("-") and not a.startswith("--")
        if a.startswith("--force") or (short_flags and "f" in a[1:]):
            return "force-pushing is blocked"
    refspecs = [a for a in args if not a.startswith("-")][1:]  # drop the remote name
    for ref in refspecs:
        target = ref.split(":")[-1].removeprefix("refs/heads/").lstrip("+")
        if target in PROTECTED:
            return f"pushing to {target} is blocked"
    if not refspecs and current_branch(project) in PROTECTED:
        return "pushing while on the default branch is blocked"
    return None


def text_to_scan(command):
    """The command with prose arguments removed, so only real file references remain."""
    command = URL.sub(" ", HEREDOC.sub(lambda m: m.group(3), command))
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        toks = list(lexer)
    except ValueError:
        return command
    kept, start, skip_next = [], 0, False
    for i, tok in enumerate(toks):
        if tok in OPERATORS:
            kept.append(tok)
            start = i + 1
            continue
        runs_code = "$(" in tok or "`" in tok  # $(cat .env) in a PR body reads the file
        if skip_next:
            skip_next = False
            if not runs_code:
                continue
        flags = MESSAGE_FLAGS.get(tuple(toks[start:start + 2]), set())
        if tok in flags:
            skip_next = True
            continue
        if not runs_code and any(tok.startswith(f + "=") for f in flags if f.startswith("--")):
            continue
        kept.append(tok)
    return " ".join(kept)


def check_bash(command, project):
    for segment in SEGMENT_SPLIT.split(command):
        toks = tokens_of(segment)
        for i, tok in enumerate(toks):
            if tok == "git" and "push" in toks[i + 1:]:
                reason = check_push(toks[toks.index("push", i + 1) + 1:], project)
                if reason:
                    return reason
            if tok == "gh" and toks[i + 1:i + 3] == ["pr", "merge"]:
                return "merging pull requests is blocked"
    for m in ENV_IN_TEXT.finditer(text_to_scan(command)):
        if (m.group(1) or "").lower() not in ENV_TEMPLATES:
            return "reading .env files is blocked"
    return None


def main():
    data = read_hook_input()
    project = project_dir(data)
    if devcrew_dir(project) is None:
        return 0
    tool = data.get("tool_name")
    tool_input = data.get("tool_input") or {}
    reason = None
    if tool == "Bash":
        reason = check_bash(tool_input.get("command") or "", project)
    elif tool == "Read":
        if is_secret_env(PurePath(tool_input.get("file_path") or "").name):
            reason = "reading .env files is blocked"
    if reason:
        print(f"devcrew guard: {reason}. Only the human merges or changes the default branch; "
              "push your feature branch and open a PR instead.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
