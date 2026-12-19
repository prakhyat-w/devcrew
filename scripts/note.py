"""Append the user's own note (read from stdin) to .devcrew/journal.md."""

import sys
from pathlib import Path

from devcrew_common import append_journal, current_branch, devcrew_dir


def main(argv=None):
    project = Path((argv or sys.argv[1:] or ["."])[0]).resolve()
    dc_dir = devcrew_dir(project)
    if dc_dir is None:
        print("devcrew: no .devcrew/ folder here. Run /devcrew:init first.", file=sys.stderr)
        return 1
    text = sys.stdin.read().strip()
    if not text:
        print("devcrew: empty note, nothing written.", file=sys.stderr)
        return 1
    append_journal(dc_dir, current_branch(project), "Your note", text)
    print("Added to .devcrew/journal.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
