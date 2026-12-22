"""Set up the current repository for devcrew. Safe to run more than once.

- .devcrew/check.sh       quality gate (from the template, if missing)
- .devcrew/config.json    devcrew's settings, with the defaults (if missing)
- CLAUDE.md              project notes (from the template, if missing)
- docs/OWNER.md          your goals and constraints, for the consultant (if missing)
- .claude/settings.json  "agent": "devcrew:coordinator", so new sessions start as the coordinator
- .gitignore             ignores devcrew's local run log, journal and state
"""

import json
import shutil
import stat
import sys
from pathlib import Path

from devcrew_common import load_config

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
AGENT = "devcrew:coordinator"
IGNORE_LINES = [".devcrew/state/", ".devcrew/runs.jsonl", ".devcrew/journal.md"]


def copy_if_missing(src, dest, done):
    if dest.exists():
        done.append(f"kept existing {dest.name}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)
    done.append(f"created {dest}")


def set_default_agent(project, done):
    path = project / ".claude" / "settings.json"
    settings = {}
    if path.is_file():
        try:
            settings = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            settings = None
        if not isinstance(settings, dict):
            done.append(f"skipped {path}: not a JSON object. Add \"agent\": \"{AGENT}\" yourself")
            return
    if settings.get("agent") == AGENT:
        done.append(f"{path} already starts sessions as {AGENT}")
        return
    if settings.get("agent"):
        done.append(f"left {path} alone: it already sets agent to {settings['agent']!r}")
        return
    settings["agent"] = AGENT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    done.append(f"set \"agent\": \"{AGENT}\" in {path}")


def update_gitignore(project, done):
    path = project / ".gitignore"
    existing = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    missing = [line for line in IGNORE_LINES if line not in existing]
    if missing:
        with open(path, "a", encoding="utf-8") as f:
            if existing and existing[-1].strip():
                f.write("\n")
            f.write("# devcrew\n" + "\n".join(missing) + "\n")
        done.append(f"added {', '.join(missing)} to .gitignore")


def main(argv=None):
    project = Path((argv or sys.argv[1:] or ["."])[0]).resolve()
    done = []
    check = project / ".devcrew" / "check.sh"
    copy_if_missing(TEMPLATES / "check.sh", check, done)
    check.chmod(check.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    copy_if_missing(TEMPLATES / "config.json", project / ".devcrew" / "config.json", done)
    copy_if_missing(TEMPLATES / "CLAUDE.md", project / "CLAUDE.md", done)
    copy_if_missing(TEMPLATES / "OWNER.md", project / "docs" / "OWNER.md", done)
    set_default_agent(project, done)
    update_gitignore(project, done)
    _, warnings = load_config(project / ".devcrew")
    done += [f"warning: {w}" for w in warnings]
    print("devcrew init:\n" + "\n".join(f"- {line}" for line in done))
    return 0


if __name__ == "__main__":
    sys.exit(main())
