"""PreToolUse hook: block actions that only the human should take.

Blocks, in projects that have a .devcrew/ directory:
- force pushes: --force, -f, a +refspec, and --force-with-lease unless
  .devcrew/config.json sets "allow_force_with_lease": true (feature branches only)
- pushing to a protected branch (main, master, the repo's default branch and any in
  "protected_branches"), including `git push` or `git push origin HEAD` while on one,
  and `git push --all` / `--mirror`
- gh pr merge
- reading .env files (.env.example and similar templates are allowed). Mentions that
  aren't file references are allowed: a URL such as `curl https://app.test/.env`, a
  commit message, a PR or issue title or body, and the text of a heredoc
- changing .devcrew/config.json: only the owner edits it
- for devcrew's consultant: writing any file except BRIEF.md (at the root or in docs/),
  and any shell command outside a short read-only list

Exit code 2 blocks the tool call and sends the reason back to Claude.
"""

import os
import re
import shlex
import sys
from pathlib import Path, PurePath

from devcrew_common import (
    CONFIG_FILE,
    DEVCREW_DIR,
    current_branch,
    default_branch,
    devcrew_dir,
    load_config,
    project_dir,
    read_hook_input,
)

ALWAYS_PROTECTED = {"main", "master"}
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
CONFIG_PATH = f"{DEVCREW_DIR}/{CONFIG_FILE}"
CONFIG_READERS = {"cat", "head", "tail", "less", "more", "grep", "jq", "wc"}
FILE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}

# What the consultant may run. Everything else, including anything that writes, is blocked.
CONSULTANT_COMMANDS = {"cd", "ls", "cat", "head", "tail", "wc", "grep", "find", "pwd",
                       "echo", "date", "sort", "diff", "stat", "file", "jq"}
CONSULTANT_GIT = {"log", "show", "diff", "status", "ls-files", "blame", "rev-parse",
                  "merge-base", "describe", "shortlog", "grep", "branch"}
CONSULTANT_GH = {("pr", "view"), ("pr", "list"), ("pr", "diff"), ("pr", "checks"),
                 ("pr", "status"), ("issue", "view"), ("issue", "list"), ("run", "view"),
                 ("run", "list"), ("release", "view"), ("release", "list"), ("repo", "view")}
FIND_ACTIONS = {"-delete", "-exec", "-execdir", "-ok", "-okdir", "-fprint", "-fprint0",
                "-fprintf", "-fls"}
BRANCH_LIST_FLAGS = {"-a", "--all", "-r", "--remotes", "-v", "-vv", "--show-current"}
BRANCH_FILTER_FLAGS = {"--list", "--merged", "--no-merged", "--contains"}  # these take names
SAFE_REDIRECT = re.compile(r"\d?>&\d|&?\d?>{1,2}\s*/dev/null")


def is_secret_env(name):
    m = re.fullmatch(r"\.env(?:\.([A-Za-z0-9_-]+))?", name)
    return bool(m) and (m.group(1) or "").lower() not in ENV_TEMPLATES


def tokens_of(segment):
    try:
        return shlex.split(segment)
    except ValueError:
        return segment.split()


def protected_branches(project, config):
    names = ALWAYS_PROTECTED | set(config["protected_branches"])
    default = default_branch(project)
    if default:
        names.add(default.removeprefix("origin/"))
    return names


def check_push(args, project, config):
    protected = protected_branches(project, config)
    for a in args:
        if a in ("--all", "--mirror"):
            return "pushing every branch at once is blocked"
        if a.startswith("--force-with-lease") or a == "--force-if-includes":
            if not config["allow_force_with_lease"]:
                return "force-pushing is blocked"
        elif a.startswith("--force") or (a.startswith("-") and not a.startswith("--") and "f" in a[1:]):
            return "force-pushing is blocked"
    refspecs = [a for a in args if not a.startswith("-")][1:]  # drop the remote name
    branch = current_branch(project)
    for ref in refspecs:
        if ref.startswith("+"):
            return "force-pushing is blocked"
        target = ref.split(":")[-1].removeprefix("refs/heads/")
        if target == "HEAD":
            target = branch
        if target in protected:
            return f"pushing to {target} is blocked"
    if not refspecs and branch in protected:
        return "pushing while on a protected branch is blocked"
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


def check_config_mention(command):
    # Also catches `cd .devcrew && echo {} > config.json`.
    if DEVCREW_DIR not in command or CONFIG_FILE not in command:
        return None
    for segment in SEGMENT_SPLIT.split(command):
        if not re.search(rf"(?:^|[\s/>\"'=]){re.escape(CONFIG_FILE)}(?=$|[\s\"';)])", segment):
            continue
        toks = tokens_of(segment)
        if not toks or toks[0] not in CONFIG_READERS or ">" in segment:
            return f"only the owner edits {CONFIG_PATH}; ask them to change it"
    return None


def check_bash(command, project, config):
    for segment in SEGMENT_SPLIT.split(command):
        toks = tokens_of(segment)
        for i, tok in enumerate(toks):
            if tok == "git" and "push" in toks[i + 1:]:
                reason = check_push(toks[toks.index("push", i + 1) + 1:], project, config)
                if reason:
                    return reason
            if tok == "gh" and toks[i + 1:i + 3] == ["pr", "merge"]:
                return "merging pull requests is blocked"
    for m in ENV_IN_TEXT.finditer(text_to_scan(command)):
        if (m.group(1) or "").lower() not in ENV_TEMPLATES:
            return "reading .env files is blocked"
    return check_config_mention(command)


def consultant_segment_ok(toks):
    cmd, args = toks[0], toks[1:]
    if any(a.startswith("--output") for a in args):
        return False
    if cmd == "git":
        if args[:1] == ["--no-pager"]:
            args = args[1:]
        if not args or args[0] not in CONSULTANT_GIT:
            return False  # global options such as -c can run programs
        if args[0] == "branch":  # listing only: a bare name would create a branch
            flags = [a for a in args[1:] if a.startswith("-")]
            names = [a for a in args[1:] if not a.startswith("-")]
            if not all(a in BRANCH_LIST_FLAGS | BRANCH_FILTER_FLAGS for a in flags):
                return False
            return not names or bool(BRANCH_FILTER_FLAGS.intersection(flags))
        if args[0] == "grep":  # -O opens results in a program of the caller's choosing
            return not any(a.startswith(("-O", "--open-files-in-pager")) for a in args)
        return True
    if cmd == "gh":
        return tuple(args[:2]) in CONSULTANT_GH
    if cmd == "find":
        return not FIND_ACTIONS.intersection(args)
    if cmd == "sort":
        return not any(a == "-o" or a.startswith("--output") for a in args)
    return cmd in CONSULTANT_COMMANDS


def check_consultant_bash(command):
    if "$(" in command or "`" in command or "<(" in command or ">(" in command:
        return "the consultant can't run command substitutions"
    if ">" in SAFE_REDIRECT.sub("", command):
        return "the consultant is read-only and can't redirect output to a file"
    for segment in SEGMENT_SPLIT.split(command):
        toks = tokens_of(segment)
        if toks and not consultant_segment_ok(toks):
            return f"the consultant is read-only; `{toks[0]}` with these arguments isn't allowed"
    return None


def resolve(project, file_path):
    path = Path(file_path)
    if not path.is_absolute():
        path = project / path
    return Path(os.path.normpath(path))


def check_file_tool(tool_input, project, consultant):
    path = resolve(project, tool_input.get("file_path") or tool_input.get("notebook_path") or "")
    root = Path(os.path.normpath(project))
    if path == root / DEVCREW_DIR / CONFIG_FILE:
        return f"only the owner edits {CONFIG_PATH}; ask them to change it"
    if consultant and path not in (root / "BRIEF.md", root / "docs" / "BRIEF.md"):
        return "the consultant may only write BRIEF.md (in the repo root or docs/)"
    return None


def main():
    data = read_hook_input()
    project = project_dir(data)
    dc_dir = devcrew_dir(project)
    if dc_dir is None:
        return 0
    config, _ = load_config(dc_dir)
    tool = data.get("tool_name")
    tool_input = data.get("tool_input") or {}
    consultant = (data.get("agent_type") or "").endswith("consultant")
    reason = None
    if tool == "Bash":
        command = tool_input.get("command") or ""
        reason = check_bash(command, project, config)
        if not reason and consultant:
            reason = check_consultant_bash(command)
    elif tool == "Read":
        if is_secret_env(PurePath(tool_input.get("file_path") or "").name):
            reason = "reading .env files is blocked"
    elif tool in FILE_TOOLS:
        reason = check_file_tool(tool_input, project, consultant)
    if reason:
        hint = (" Only the human merges or changes protected branches; push your feature "
                "branch and open a PR instead." if "push" in reason or "merg" in reason else "")
        print(f"devcrew guard: {reason}.{hint}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
