"""Stop hook: keep the coordinator's last few replies for /devcrew:consult.

The consultant runs in its own context and can't see the conversation, so this saves
each final reply to .devcrew/state/messages.json (newest first, KEEP entries). Replies
that relay a consultant review are skipped, so a second /devcrew:consult still looks at
the coordinator's own work.
"""

import json
import sys
import time

from devcrew_common import STATE_DIR, devcrew_dir, project_dir, read_hook_input

KEEP = 3
MAX_CHARS = 20_000
MESSAGES_FILE = "messages.json"
RELAY_PREFIX = "consultant review"


def main():
    data = read_hook_input()
    dc_dir = devcrew_dir(project_dir(data))
    if dc_dir is None:
        return 0
    text = (data.get("last_assistant_message") or "").strip()
    if not text or text.lstrip("#*> ").lower().startswith(RELAY_PREFIX):
        return 0
    state = dc_dir / STATE_DIR
    state.mkdir(exist_ok=True)
    path = state / MESSAGES_FILE
    try:
        messages = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(messages, list):
            messages = []
    except (OSError, ValueError):
        messages = []
    messages.insert(0, {
        "ts": time.strftime("%Y-%m-%d %H:%M", time.localtime()),
        "session_id": data.get("session_id"),
        "text": text[:MAX_CHARS],
    })
    path.write_text(json.dumps(messages[:KEEP], indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
