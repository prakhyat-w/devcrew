"""PreToolUse hook: block actions that only the human should take.

In projects that have a .devcrew/ directory, it blocks:
- force pushes: --force, -f, a +refspec, and --force-with-lease unless
  .devcrew/config.json sets "allow_force_with_lease": true (feature branches only)
- pushes to a protected branch (main, master, the repo's default branch and any in
  "protected_branches"), including `git push` or `git push origin HEAD` while on one,
  `git push --all` / `--mirror`, and pushes whose arguments come from a variable
- merging PRs with gh (`gh pr merge`, or `gh api` / curl calls to GitHub's API that
  merge a PR, move a branch ref or change branch protection)
- reading .env files (.env.example and similar templates are allowed), overwriting an
  existing one, staging one for a commit, and a recursive grep that would print one
- changing .devcrew/config.json or deleting .devcrew/, which only the owner does
- for the consultant: writing any file except BRIEF.md, any shell command outside a
  read-only list, reading outside the project, and web fetches that could carry data
- for the reviewer: commands that change the branch or files in the project
- starting devcrew's writer or reviewer on a model other than the one "models" sets
  in .devcrew/config.json, or on any model of the agent's choosing when it sets none

Commands are checked inside `bash -c`, `eval`, `$(...)`, backticks, `find -exec`,
wrappers such as `sudo`, `env` and `xargs`, and heredocs fed to an interpreter, with git
and gh recognized by any path (/usr/bin/git, git.exe). Text that doesn't run is ignored:
comments, URLs, commit and tag messages, PR titles and bodies, echoed text, searches,
and heredoc bodies that a command reads as data.

This is a guardrail against an agent's mistakes, not a sandbox: an agent that writes a
script to get around it can. Exit code 2 blocks the tool call and tells Claude why.
"""

import fnmatch
import os
import re
import shlex
import sys
from pathlib import Path, PurePath
from urllib.parse import urlsplit

from devcrew_common import (
    CONFIG_FILE,
    DEVCREW_DIR,
    MODEL_ROLES,
    config_file_error,
    current_branch,
    default_branch,
    devcrew_dir,
    load_config,
    project_dir,
    read_hook_input,
)

ALWAYS_PROTECTED = {"main", "master"}
PR_HINT = (" Only the human merges or changes protected branches; push your feature "
           "branch and open a PR instead.")
MAX_DEPTH = 4  # how deep to follow nested shells and substitutions
TOO_DEEP = "this command nests shells or substitutions too deeply to check; split it up."

# Shell parsing
SEPARATOR_CHARS = set(";|&()\n")  # a token made only of these ends a simple command
PIPES = {"|", "|&"}
REDIRECT = re.compile(r"\d*(?:>>?|>&|>\||<|<&|<>)|&>>?")
SEGMENT_SPLIT = re.compile(r"&&|\|\||[;|\n&]")  # fallback when a command doesn't parse
ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
KEYWORDS = {"if", "then", "elif", "else", "while", "until", "do", "!", "{"}  # a command follows
SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
INTERPRETERS = SHELLS | {"python", "python3", "node", "ruby", "perl", "php", "deno", "bun"}
# Commands that run another command: their options that take a value, and how many plain
# arguments come before the command (timeout's duration, flock's lock file).
WRAPPERS = {
    "sudo": ({"-u", "-g", "-C", "-p", "-U", "-h", "-r", "-t", "-D"}, 0),
    "doas": ({"-u", "-C"}, 0),
    "env": ({"-u", "-C", "-S"}, 0),
    "xargs": ({"-I", "-n", "-P", "-L", "-d", "-E", "-s", "-a"}, 0),
    "timeout": ({"-s", "-k", "--signal", "--kill-after"}, 1),
    "nice": ({"-n"}, 0),
    "ionice": ({"-c", "-n", "-p"}, 0),
    "watch": ({"-n", "-d"}, 0),
    "flock": ({"-w", "-E"}, 1),
    "nohup": (set(), 0), "time": (set(), 0), "command": (set(), 0), "exec": (set(), 0),
    "builtin": (set(), 0), "stdbuf": (set(), 0), "unbuffer": (set(), 0), "chronic": (set(), 0),
}
# Commands that never run their arguments, so a `git push` among them is just text.
INERT = {"echo", "printf", "grep", "egrep", "fgrep", "rg", "ag", "ack", "cat", "less", "more",
         "head", "tail", "wc", "sort", "uniq", "jq", "yq", "man", "which", "type", "whereis",
         "ls", "diff", "cmp", "file", "stat", "touch", "mkdir", "test", "[", "true", "false",
         "basename", "dirname", "realpath", "readlink", "tr", "cut", "column", "nl", "tee"}
# Heredoc bodies are text handed to a command (often a PR body), unless the command runs them.
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1([^\n]*)\n.*?\n[ \t]*\2[ \t]*(?=\n|$)", re.S)
URL = re.compile(r"\b[A-Za-z][A-Za-z0-9+.-]*://[^\s\"'<>]*")
SUBST = "__devcrew_subst__"  # stands in for a $(...) or `...` whose output can't be known
CURRENT_BRANCH = "__devcrew_current_branch__"
CURRENT_BRANCH_COMMANDS = {
    ("git", "branch", "--show-current"),
    ("git", "rev-parse", "--abbrev-ref", "HEAD"),
    ("git", "symbolic-ref", "--short", "HEAD"),
    ("git", "symbolic-ref", "--short", "-q", "HEAD"),
}
# Options whose value is prose (a commit message, PR title or body), per command.
MESSAGE_FLAGS = {
    ("git", "commit"): {"-m", "--message"},
    ("git", "tag"): {"-m", "--message"},
    ("git", "merge"): {"-m", "--message"},
    ("git", "stash"): {"-m", "--message"},
    ("gh", "pr"): {"-t", "--title", "-b", "--body"},
    ("gh", "issue"): {"-t", "--title", "-b", "--body"},
    ("gh", "release"): {"-t", "--title", "-n", "--notes"},
}
PROSE_FIELDS = ("body=", "title=", "message=", "description=")  # gh api -f body=...
PRINTERS = {"echo", "printf"}
COPIERS = {"cp", "mv", "install", "ln"}  # their last argument is written, not read

# git and GitHub
GIT_GLOBAL_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace",
                         "--exec-path", "--config-env", "--super-prefix"}
PUSH_OPTIONS_WITH_VALUE = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
GITHUB_WRITES_BLOCKED = re.compile(r"(?:^|/)(?:pulls/[^/\s]+/merge|merges|git/refs|"
                                   r"branches/[^\s]+/protection|rulesets)\b")
GH_GRAPHQL_BLOCKED = re.compile(r"\b(?:mergePullRequest|enablePullRequestAutoMerge|updateRefs?|"
                                r"deleteRef|(?:create|update|delete)BranchProtectionRule)\b")
GH_FIELD_FLAGS = ("-f", "-F", "--field", "--raw-field", "--input")
CURL_DATA_FLAGS = ("-d", "--data", "--data-raw", "--data-binary", "--data-urlencode", "--json",
                   "-F", "--form", "-T", "--upload-file")

# Files
ENV_TEMPLATES = {"example", "sample", "template", "dist"}
ENV_NAME = re.compile(r"\.env(?:[.*][A-Za-z0-9_.*-]*)?")
ENV_IN_TEXT = re.compile(r"(?:^|(?<=[\s/=\"'<>`(:\\]))" + ENV_NAME.pattern + r"(?=$|[\s\"';|&)<>`])")
ENV_NAME_ONLY = {"ls", "stat", "test", "[", "touch", "chmod", "realpath", "basename", "dirname"}
# Options that name a .env file without printing it: load it into a process, or leave it out.
ENV_FILE_FLAGS = ("--env-file", "--dotenv", "--exclude", "--exclude-dir", "--glob", "--iglob")
ENV_GIT_NAME_ONLY = {"check-ignore", "rm", "status", "ls-files"}
GREPS = {"grep", "egrep", "fgrep"}
CONFIG_PATH = f"{DEVCREW_DIR}/{CONFIG_FILE}"
CONFIG_READERS = {"cat", "head", "tail", "less", "more", "grep", "jq", "wc", "ls", "stat",
                  "file", "test", "[", "diff"}
CONFIG_GIT_READS = {"diff", "log", "show", "status", "add", "blame", "ls-files"}
DELETERS = {"rm", "rmdir", "unlink", "shred", "truncate"}
FILE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
SEARCH_TOOLS = {"Read", "Grep", "Glob"}
AGENT_TOOLS = {"Agent", "Task"}

# The consultant: read-only commands only, inside the project.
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
MAX_FETCH_PATH = 120  # a long URL path could carry the project's contents out

# The reviewer runs the project's checks, so it keeps a shell, minus these.
REVIEWER_GIT_WRITES = {"checkout", "switch", "reset", "restore", "commit", "clean", "rm", "mv",
                       "merge", "rebase", "cherry-pick", "revert", "am", "apply", "push", "pull",
                       "tag", "stash", "update-ref", "worktree"}
REVIEWER_GIT_READ_FORMS = {("stash", "list"), ("stash", "show"), ("worktree", "list"),
                           ("tag", "-l"), ("tag", "--list")}


# ---------------------------------------------------------------------------
# Shell parsing

def lex(command):
    """shlex tokens with operators and newlines split out, or None if it doesn't parse.

    Comments are removed beforehand by strip_comments; `#` inside a word isn't one.
    """
    lexer = shlex.shlex(command.replace("\\\n", " "), posix=True, punctuation_chars="();<>|&\n")
    lexer.whitespace = " \t\r"  # a newline separates commands, like ;
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        return list(lexer)
    except ValueError:
        return None


def is_separator(tok):
    return bool(tok) and set(tok) <= SEPARATOR_CHARS


def tokens_of(text):
    try:
        return shlex.split(text)
    except ValueError:
        return text.split()


def strip_comments(command):
    """Remove shell comments: a # at the start of a word, outside quotes, to the line's end."""
    out, quote, i = [], None, 0
    while i < len(command):
        c = command[i]
        if quote:
            if c == "\\" and quote == '"':
                out.append(command[i:i + 2])
                i += 2
                continue
            if c == quote:
                quote = None
        elif c == "\\":
            out.append(command[i:i + 2])
            i += 2
            continue
        elif c in "'\"":
            quote = c
        elif c == "#" and (i == 0 or command[i - 1] in " \t\n;&|("):
            end = command.find("\n", i)
            i = len(command) if end < 0 else end
            continue
        out.append(c)
        i += 1
    # An unclosed quote means we may have misread it: keep the original, which checks more.
    return command if quote else "".join(out)


def segments(command):
    """Split a command into simple commands, respecting quotes."""
    toks = lex(command)
    if toks is None:
        return [tokens_of(seg) for seg in SEGMENT_SPLIT.split(command)]
    out, current = [], []
    for tok in toks:
        if is_separator(tok):
            out.append(current)
            current = []
        else:
            current.append(tok)
    return [seg for seg in out + [current] if seg]


def program(tok):
    """The program a token names: /usr/bin/git and git.exe both give "git"."""
    name = re.split(r"[\\/]", tok)[-1]
    return name[:-4] if name.lower().endswith(".exe") else name


def substitutions(command):
    """Return (command with each $(...) and `...` replaced by a placeholder, their bodies).

    Single-quoted text is left alone: the shell doesn't run substitutions there.
    """
    out, bodies, quote, i = [], [], None, 0
    while i < len(command):
        c = command[i]
        if quote == "'":
            if c == "'":
                quote = None
        elif c == "\\":
            out.append(command[i:i + 2])
            i += 2
            continue
        elif c == "'" and quote is None:
            quote = "'"
        elif c == '"':
            quote = None if quote == '"' else '"'
        elif command.startswith("$(", i) or c == "`":
            if c == "`":
                j = command.find("`", i + 1)
                j = len(command) if j < 0 else j + 1
                body = command[i + 1:j - 1]
            else:
                depth, j = 1, i + 2
                while j < len(command) and depth:
                    depth += {"(": 1, ")": -1}.get(command[j], 0)
                    j += 1
                body = command[i + 2:j - 1 if not depth else j]
            bodies.append(body)
            out.append(CURRENT_BRANCH if tuple(tokens_of(body)) in CURRENT_BRANCH_COMMANDS else SUBST)
            i = j
            continue
        out.append(c)
        i += 1
    return "".join(out), bodies


def pipeline_around(prefix, suffix):
    """The tokens of the pipeline a heredoc belongs to, from the text around its <<."""
    def cut(text, last):
        tokens = lex(text) or tokens_of(text)
        breaks = [i for i, t in enumerate(tokens) if is_separator(t) and t not in PIPES]
        if not breaks:
            return tokens
        return tokens[breaks[-1] + 1:] if last else tokens[:breaks[0]]
    return cut(prefix, last=True) + cut(suffix, last=False)


def runs_stdin(toks):
    """True if an interpreter here reads its program from stdin: `bash`, `python3 -`,
    `cat <<EOF | sh`, but not `sh run.sh` or `python3 script.py`."""
    for i, tok in enumerate(toks):
        if program(tok) not in INTERPRETERS:
            continue
        rest = []
        for t in toks[i + 1:]:
            if is_separator(t) or REDIRECT.fullmatch(t) or t.startswith("<<"):
                break
            rest.append(t)
        if next((t for t in rest if not t.startswith("-") or t == "-"), None) in (None, "-"):
            return True
    return False


def keep_runnable_heredocs(command):
    """Drop heredoc bodies, except ones an interpreter runs as its program."""
    def replace(m):
        line_start = command.rfind("\n", 0, m.start()) + 1
        if runs_stdin(pipeline_around(command[line_start:m.start()], m.group(3))):
            return m.group(0)
        return m.group(3)
    return HEREDOC.sub(replace, command)


def prepare(command):
    """The command as the shell would run it, with comments, data heredocs and
    substitutions taken out. Returns (command, substitution bodies)."""
    return substitutions(strip_comments(keep_runnable_heredocs(command)))


def split_redirects(toks):
    """Return (words, files written by redirection, whether there's a heredoc)."""
    words, writes, heredoc, i = [], [], False, 0
    while i < len(toks):
        tok = toks[i]
        nxt = toks[i + 1] if i + 1 < len(toks) else ""
        if tok.isdigit() and REDIRECT.fullmatch(nxt):
            i += 1  # the 2 in 2>&1 belongs to the redirection, not the command
        elif tok in ("<<", "<<-", "<<<"):
            heredoc = True
            i += 2
        elif REDIRECT.fullmatch(tok):
            if ">" in tok and not tok.endswith("&"):
                writes.append(nxt)
            i += 2
        else:
            words.append(tok)
            i += 1
    return words, writes, heredoc


def command_index(words, start=0):
    """Index of the command these words run, past variable assignments and wrappers
    (sudo, env, xargs, timeout, ...), or None if there's none."""
    i = start
    while i < len(words):
        if ASSIGNMENT.match(words[i]) or words[i] in KEYWORDS:
            i += 1
            continue
        wrapper = WRAPPERS.get(program(words[i]))
        if wrapper is None:
            return i
        value_flags, positional = wrapper
        i += 1
        while i < len(words) and words[i].startswith("-"):
            i += 2 if words[i] in value_flags else 1
        i += positional
    return None


def shell_script(args):
    """The script a shell runs with -c (also -lc, -ec and similar), if any."""
    for i, a in enumerate(args):
        if a.startswith("-") and not a.startswith("--") and "c" in a[1:]:
            return args[i + 1] if i + 1 < len(args) else ""
        if not a.startswith("-"):
            return None
    return None


def find_exec_commands(args):
    """The commands `find ... -exec CMD ... ;` runs."""
    out, i = [], 0
    while i < len(args):
        if args[i] in ("-exec", "-execdir", "-ok", "-okdir"):
            j = i + 1
            while j < len(args) and args[j] not in (";", "\\;", "+"):
                j += 1
            out.append(args[i + 1:j])
            i = j
        i += 1
    return out


def gh_api_prose_free(toks):
    """gh api's -f body=... fields are prose; other fields, such as sha=..., are kept."""
    words, i = [], 0
    while i < len(toks):
        tok = toks[i]
        if tok in GH_FIELD_FLAGS and i + 1 < len(toks):
            if not toks[i + 1].startswith(PROSE_FIELDS):
                words += toks[i:i + 2]
            i += 2
            continue
        value = next((tok[len(f):] for f in ("--field=", "--raw-field=") if tok.startswith(f)), None)
        if value is None and tok[:2] in ("-f", "-F") and len(tok) > 2:
            value = tok[2:]
        if value is None or not value.startswith(PROSE_FIELDS):
            words.append(tok)
        i += 1
    return words


def prose_free(toks):
    """A simple command's words minus prose: message values, PR text and echoed text."""
    prog = program(toks[0])
    if prog in PRINTERS:
        return toks[:1]
    if prog == "gh" and toks[1:2] == ["api"]:
        return gh_api_prose_free(toks)
    flags = MESSAGE_FLAGS.get((prog, toks[1] if len(toks) > 1 else ""), set())
    short = {f[1] for f in flags if len(f) == 2}
    words, skip = [], False
    for tok in toks:
        if skip:
            skip = False
            continue
        if tok in flags:
            skip = True
            continue
        if any(tok.startswith(f + "=") for f in flags if f.startswith("--")):
            continue
        if short and tok.startswith("-") and not tok.startswith("--"):
            letters = tok[1:]
            hit = next((k for k, ch in enumerate(letters) if ch in short), None)
            if hit is not None:
                skip = hit == len(letters) - 1  # -am "msg"; -m"msg" holds the value itself
                continue
        words.append(tok)
    return words


# ---------------------------------------------------------------------------
# git and GitHub

def git_subcommand(args):
    """Return (subcommand, its arguments, reason) after git's global options."""
    i = 0
    while i < len(args):
        a = args[i]
        if a in GIT_GLOBAL_WITH_VALUE:
            value = args[i + 1] if i + 1 < len(args) else ""
            if a == "-c" and value.lower().startswith("alias."):
                return None, [], "defining git aliases on the command line is blocked."
            i += 2
        elif a.startswith("-"):
            i += 1
        else:
            return a, args[i + 1:], None
    return None, [], None


def git_dir_option(args):
    """The -C directory given to git, if any."""
    for i, a in enumerate(args[:-1]):
        if a == "-C":
            return args[i + 1]
    return None


def protected_branches(project, config):
    names = ALWAYS_PROTECTED | set(config["protected_branches"])
    default = default_branch(project)
    if default:
        names.add(default.removeprefix("origin/"))
    return names


def push_reason(args, project, config):
    if config["unreadable"]:
        return (f"pushing is blocked until the owner fixes {CONFIG_PATH} "
                f"({config['unreadable']}), because it may protect more branches")
    plain, skip = [], False
    for a in args:
        if skip:
            skip = False
            continue
        if "$" in a or SUBST in a or "{}" in a:  # {} is filled in by xargs or find
            return "pushing with arguments from a variable or command is blocked; use literal names"
        if a in PUSH_OPTIONS_WITH_VALUE:
            skip = True
        elif a in ("--all", "--mirror"):
            return "pushing every branch at once is blocked"
        elif a.startswith("--force-with-lease") or a == "--force-if-includes":
            if not config["allow_force_with_lease"]:
                return "force-pushing is blocked"
        elif a.startswith("--force") or (a.startswith("-") and not a.startswith("--") and "f" in a[1:]):
            return "force-pushing is blocked"
        elif not a.startswith("-"):
            plain.append(a)
    refspecs = plain[1:]  # drop the remote name
    protected = protected_branches(project, config)
    branch = current_branch(project)
    for ref in refspecs:
        if ref.startswith("+"):
            return "force-pushing is blocked"
        target = ref.split(":")[-1].removeprefix("refs/heads/")
        if target in ("HEAD", "@", CURRENT_BRANCH):
            target = branch
        if target in protected:
            return f"pushing to {target} is blocked"
    if not refspecs and branch in protected and "--tags" not in args:
        return "pushing while on a protected branch is blocked"
    return None


def check_push(args, project, config):
    reason = push_reason(args, project, config)
    return reason + "." + PR_HINT if reason else None


def has_flag(args, flags):
    """True if any of these flags appears, as `-f x`, `-fx` or `--field=x`."""
    return any(a in flags or a.startswith(tuple(f + "=" for f in flags if f.startswith("--")))
               or any(len(f) == 2 and a.startswith(f) and len(a) > 2 for f in flags)
               for a in args)


def request_method(args, method_flags, data_flags):
    for i, a in enumerate(args):
        for flag in method_flags:
            if a == flag and i + 1 < len(args):
                return args[i + 1].upper()
            if flag.startswith("--") and a.startswith(flag + "="):
                return a.split("=", 1)[1].upper()
            if len(flag) == 2 and a.startswith(flag) and len(a) > 2:
                return a[2:].upper()
    # Both gh api and curl send a POST when data is given and no method is set.
    return "POST" if has_flag(args, data_flags) else "GET"


def github_write_reason(args, method_flags, data_flags):
    values = [a for a in args if not a.startswith("-")]
    if "graphql" in values or any(v.rstrip("/").endswith("/graphql") for v in values):
        blocked = GH_GRAPHQL_BLOCKED.search(" ".join(args))
    else:
        blocked = (request_method(args, method_flags, data_flags) != "GET"
                   and any(GITHUB_WRITES_BLOCKED.search(v) for v in values))
    if blocked:
        return "merging PRs or changing branches through the GitHub API is blocked." + PR_HINT
    return None


def gh_reason(args):
    if any(args[i:i + 2] == ["pr", "merge"] for i in range(len(args))):
        return "merging pull requests is blocked." + PR_HINT
    if args[:1] == ["api"]:
        return github_write_reason(args[1:], ("-X", "--method"), GH_FIELD_FLAGS)
    if args[:2] == ["repo", "sync"] and "--force" in args:
        return "force-syncing a branch is blocked." + PR_HINT
    return None


def curl_reason(args):
    if not any("api.github.com" in a for a in args):
        return None
    return github_write_reason(args, ("-X", "--request"), CURL_DATA_FLAGS)


# ---------------------------------------------------------------------------
# Checks on shell commands

def is_secret_env(name):
    """.env and .env.local are secret; .env.example and .env.local.example aren't."""
    if not ENV_NAME.fullmatch(name):
        return False
    rest = name[len(".env"):]
    if "*" in rest:
        return True  # a glob such as .env* can match the real file
    return rest.rsplit(".", 1)[-1].lower() not in ENV_TEMPLATES


def env_mentions(words):
    return any(is_secret_env(m.group(0)) for m in ENV_IN_TEXT.finditer(" ".join(words)))


def env_reason(prog, words):
    if prog in ENV_NAME_ONLY:
        return None
    if prog == "git":
        sub, sub_args, _ = git_subcommand(words[1:])
        if sub in ENV_GIT_NAME_ONLY:
            return None
        if sub == "add" and env_mentions(sub_args):
            return "staging a .env file for a commit is blocked."
    kept, skip = [], False
    for w in words:
        if skip:
            skip = False
        elif w in ENV_FILE_FLAGS:
            skip = True
        elif not w.startswith(tuple(f + "=" for f in ENV_FILE_FLAGS)):
            kept.append(w)
    return "reading .env files is blocked." if env_mentions(kept) else None


def secret_env_in(directory):
    try:
        return any(is_secret_env(name) for name in os.listdir(directory))
    except OSError:
        return False


def recursive_grep_reason(prog, words, project):
    """grep -r prints whatever it finds, including the lines of a .env file."""
    if prog not in GREPS:
        return None
    args = words[1:]
    recursive = any(a in ("--recursive", "--dereference-recursive", "--directories=recurse")
                    or (a.startswith("-") and not a.startswith("--") and set(a[1:]) & {"r", "R"})
                    for a in args)
    excludes = [a.split("=", 1)[1] for a in args if a.startswith("--exclude=")]
    includes = [a.split("=", 1)[1] for a in args if a.startswith("--include=")]
    if (not recursive or any(fnmatch.fnmatch(".env", pat) for pat in excludes)
            or (includes and not any(fnmatch.fnmatch(".env", pat) for pat in includes))):
        return None
    plain = [a for a in args if not a.startswith("-")]
    searched = plain[1:] or ["."]  # the first plain argument is the pattern
    if any(secret_env_in(resolve(project, path)) for path in searched):
        return ("a recursive grep here would print your .env file; add --exclude='.env*' "
                "or use git grep, which skips untracked files.")
    return None


def file_exists(project, target):
    try:
        return resolve(project, target).exists()
    except (OSError, ValueError):
        return True  # can't tell: assume it exists, the cautious answer


def overwrite_env_reason(targets, project):
    """Creating .env from a template is fine; replacing an existing one loses secrets."""
    if any(is_secret_env(PurePath(t).name) and file_exists(project, t) for t in targets):
        return "overwriting an existing .env file is blocked."
    return None


def is_devcrew_dir(tok):
    return tok.replace("\\", "/").rstrip("/").split("/")[-1] == DEVCREW_DIR


def names_config(tok, command):
    tok = tok.replace("\\", "/")
    return tok.endswith(CONFIG_PATH) or (tok == CONFIG_FILE and DEVCREW_DIR in command)


def config_reason(prog, words, writes, command):
    reason = f"only the owner edits {CONFIG_PATH}; ask them to change it."
    if any(names_config(w, command) or is_devcrew_dir(w) for w in writes):
        return reason
    if (prog in DELETERS or prog == "mv") and any(is_devcrew_dir(w) for w in words[1:]):
        return f"deleting or moving {DEVCREW_DIR}/ turns off devcrew's guardrails; only the owner does that."
    if not any(names_config(w, command) for w in words[1:]):
        return None
    if prog == "git":
        sub, _, _ = git_subcommand(words[1:])
        return None if sub in CONFIG_GIT_READS else reason
    return None if prog in CONFIG_READERS else reason


def run_reason(words, project, config, depth):
    """git push, gh merges and GitHub API writes in the command these words run."""
    if depth > MAX_DEPTH:
        return TOO_DEEP
    i = command_index(words)
    if i is None:
        return None
    prog, rest = program(words[i]), words[i + 1:]
    if prog == "git":
        sub, sub_args, reason = git_subcommand(rest)
        return reason or (check_push(sub_args, project, config) if sub == "push" else None)
    if prog == "gh":
        return gh_reason(rest)
    if prog == "curl":
        return curl_reason(rest)
    if prog in INERT:
        return None
    if prog in SHELLS:
        script = shell_script(rest)
        return check_shell(script, project, config, depth + 1) if script else None
    if prog == "eval":
        return check_shell(" ".join(rest), project, config, depth + 1)
    if prog == "find":
        return next(filter(None, (run_reason(cmd, project, config, depth + 1)
                                  for cmd in find_exec_commands(rest))), None)
    # An unknown program might run a command it's given (npx, script -c, a custom wrapper).
    for j in range(i + 1, len(words)):
        if program(words[j]) in ("git", "gh"):
            return run_reason(words[j:], project, config, depth + 1)
    return None


def check_shell(command, project, config, depth=0):
    """Everything the guard checks in a shell command, including nested commands."""
    if depth > MAX_DEPTH:
        return TOO_DEEP
    command, bodies = prepare(command)
    for body in bodies:
        reason = check_shell(body, project, config, depth + 1)
        if reason:
            return reason
    for toks in segments(command):
        words, writes, _ = split_redirects(toks)
        reason = run_reason(words, project, config, depth)
        if reason:
            return reason
        i = command_index(words)
        if i is None:
            continue
        readable = prose_free([URL.sub("", w) for w in words[i:]])
        prog = program(words[i])
        if prog in COPIERS and len(readable) > 2:
            writes = writes + [readable.pop()]
        reason = (env_reason(prog, readable) or overwrite_env_reason(writes, project)
                  or recursive_grep_reason(prog, readable, project)
                  or config_reason(prog, readable, writes, command))
        if reason:
            return reason
    return None


# ---------------------------------------------------------------------------
# Agent-specific rules

def inside(project, path_text):
    try:
        path = Path(os.path.expanduser(path_text))
    except (RuntimeError, ValueError):
        return False
    if not path.is_absolute():
        path = project / path
    root = os.path.normcase(os.path.normpath(project))
    full = os.path.normcase(os.path.normpath(path))
    return full == root or full.startswith(root.rstrip(os.sep) + os.sep)


def looks_like_outside_path(value):
    return value.startswith(("/", "~", "\\")) or ".." in value or bool(re.match(r"[A-Za-z]:[\\/]", value))


def consultant_segment_ok(toks):
    cmd, args = program(toks[0]), toks[1:]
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
    if cmd == "sort":  # -o writes a file, also inside combined flags such as -uo
        return not any(a.startswith("--output") or (a.startswith("-") and not a.startswith("--")
                                                    and "o" in a[1:]) for a in args)
    return cmd in CONSULTANT_COMMANDS


def consultant_bash_reason(command, project):
    command = strip_comments(command)
    if any(s in command for s in ("$(", "`", "<(", ">(")):
        return "the consultant can't run command substitutions."
    if "$" in command:
        return "the consultant can't use shell variables; write paths out in full."
    for toks in segments(command):
        words, writes, heredoc = split_redirects(toks)
        if heredoc or any(w != "/dev/null" for w in writes):
            return "the consultant is read-only and can't use redirections or heredocs."
        if words and not consultant_segment_ok(words):
            return f"the consultant is read-only; `{words[0]}` with these arguments isn't allowed."
        for w in words[1:]:
            value = w.split("=", 1)[-1] if w.startswith("-") else w
            if looks_like_outside_path(value) and not inside(project, value):
                return "the consultant can only read inside the project."
    return None


def consultant_fetch_reason(url):
    parts = urlsplit(url or "")
    if parts.query or parts.fragment or len(parts.path) > MAX_FETCH_PATH:
        return ("the consultant can't fetch URLs with a query string, a fragment or a long "
                "path, which could carry the project's contents out.")
    return None


def reviewer_reason(command, project, depth=0):
    if depth > MAX_DEPTH:
        return TOO_DEEP
    command, bodies = prepare(command)
    for body in bodies:
        reason = reviewer_reason(body, project, depth + 1)
        if reason:
            return reason
    for toks in segments(command):
        words, writes, _ = split_redirects(toks)
        if any(w != "/dev/null" and inside(project, w) for w in writes):
            return "the reviewer is read-only and can't write files in the project."
        reason = reviewer_command_reason(words, project, depth)
        if reason:
            return reason
    return None


def reviewer_command_reason(words, project, depth):
    if depth > MAX_DEPTH:
        return TOO_DEEP
    i = command_index(words)
    if i is None:
        return None
    prog, rest = program(words[i]), words[i + 1:]
    in_project = [a for a in rest if not a.startswith("-") and inside(project, a)]
    if prog in DELETERS:
        return "the reviewer is read-only and can't delete files."
    if prog == "mv" and in_project:
        return "the reviewer is read-only and can't move files."
    if prog == "tee" and in_project:
        return "the reviewer is read-only and can't write files in the project."
    if prog == "sed" and any(a.startswith("--in-place") or (a.startswith("-") and not a.startswith("--")
                                                             and "i" in a[1:]) for a in rest):
        return "the reviewer is read-only and can't edit files with sed -i."
    if prog == "find":
        if "-delete" in rest:
            return "the reviewer is read-only and can't delete files."
        return next(filter(None, (reviewer_command_reason(cmd, project, depth + 1)
                                  for cmd in find_exec_commands(rest))), None)
    if prog in SHELLS:
        script = shell_script(rest)
        return reviewer_reason(script, project, depth + 1) if script else None
    if prog == "eval":
        return reviewer_reason(" ".join(rest), project, depth + 1)
    if prog == "git":
        workdir = git_dir_option(rest)
        if workdir and not inside(project, workdir):
            return None  # a different checkout, such as a copy in /tmp
        sub, sub_args, _ = git_subcommand(rest)
        if sub == "branch" and any(a in ("-d", "-D", "-m", "-M", "--delete", "--move") for a in sub_args):
            return "the reviewer is read-only and can't delete or rename branches."
        if sub in REVIEWER_GIT_WRITES and (sub, (sub_args or [""])[0]) not in REVIEWER_GIT_READ_FORMS:
            return f"the reviewer is read-only and can't run `git {sub}`."
    return None


# ---------------------------------------------------------------------------
# File tools

def resolve(project, file_path):
    path = Path(file_path)
    if not path.is_absolute():
        path = project / path
    return Path(os.path.normpath(path))


def same_path(a, b):
    return os.path.normcase(str(a)) == os.path.normcase(str(b))  # case-insensitive on Windows


def file_tool_reason(tool_input, project, consultant):
    path = resolve(project, tool_input.get("file_path") or tool_input.get("notebook_path") or "")
    root = Path(os.path.normpath(project))
    if same_path(path, root / DEVCREW_DIR / CONFIG_FILE):
        return f"only the owner edits {CONFIG_PATH}; ask them to change it."
    if overwrite_env_reason([str(path)], project):
        return "changing an existing .env file is blocked."
    if consultant and not any(same_path(path, p) for p in (root / "BRIEF.md", root / "docs" / "BRIEF.md")):
        return "the consultant may only write BRIEF.md (in the repo root or docs/)."
    return None


def search_tool_reason(tool, tool_input, project, consultant):
    path = tool_input.get("file_path") or tool_input.get("path") or ""
    file_glob = tool_input.get("glob") or ""  # Grep's file filter; Glob only lists names
    if tool != "Glob" and (is_secret_env(PurePath(path).name) or is_secret_env(PurePath(file_glob).name)):
        return "reading .env files is blocked."
    if consultant:
        if path and not inside(project, path):
            return "the consultant can only read inside the project."
        pattern = (tool_input.get("pattern") or "") if tool == "Glob" else ""
        if looks_like_outside_path(pattern) and not inside(project, pattern):
            return "the consultant can only read inside the project."
    return None


def agent_reason(tool_input, config):
    """The writer and reviewer run on the model the owner set in config.json, or on their own default."""
    started = tool_input.get("subagent_type") or ""
    for role, name in MODEL_ROLES.items():
        if started != f"devcrew:{name}":
            continue
        wanted, got = config["models"].get(role), tool_input.get("model")
        if wanted and got != wanted:
            return (f'the owner set models.{role} to "{wanted}" in .devcrew/config.json: '
                    f'start devcrew:{name} with model "{wanted}"')
        if not wanted and got:
            return (f"only the owner picks the {role}'s model: start devcrew:{name} without a model, "
                    f"or ask the owner to set models.{role} in .devcrew/config.json")
    return None


def main():
    data = read_hook_input()
    project = project_dir(data)
    dc_dir = devcrew_dir(project)
    if dc_dir is None:
        return 0
    config, _ = load_config(dc_dir)
    config["unreadable"] = config_file_error(dc_dir)
    tool = data.get("tool_name")
    tool_input = data.get("tool_input") or {}
    agent = data.get("agent_type") or ""
    consultant, reviewer = agent.endswith("consultant"), agent.endswith("code-reviewer")
    reason = None
    if tool == "Bash":
        command = tool_input.get("command") or ""
        reason = check_shell(command, project, config)
        if not reason and consultant:
            reason = consultant_bash_reason(command, project)
        if not reason and reviewer:
            reason = reviewer_reason(command, project)
    elif tool in SEARCH_TOOLS:
        reason = search_tool_reason(tool, tool_input, project, consultant)
    elif tool in FILE_TOOLS:
        reason = file_tool_reason(tool_input, project, consultant)
    elif tool in AGENT_TOOLS:
        reason = agent_reason(tool_input, config)
    elif tool == "WebFetch" and consultant:
        reason = consultant_fetch_reason(tool_input.get("url"))
    if reason:
        print(f"devcrew guard: {reason}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
