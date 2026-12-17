"""Stop hook: record the main session's (the coordinator's) running token usage.

The transcript total is cumulative, so stats keeps the last record per session.
"""

import sys

from devcrew_common import append_run, devcrew_dir, project_dir, read_hook_input, transcript_usage


def main():
    data = read_hook_input()
    dc_dir = devcrew_dir(project_dir(data))
    if dc_dir is None:
        return 0
    tokens, model = transcript_usage(data.get("transcript_path"))
    if any(tokens.values()):
        append_run(dc_dir, {
            "role": "coordinator",
            "session_id": data.get("session_id"),
            "model": model,
            "tokens": tokens,
        })
    return 0


if __name__ == "__main__":
    sys.exit(main())
