---
name: note
description: Add the user's own note to the devcrew journal (.devcrew/journal.md), for example where they had to step in or something they noticed.
disable-model-invocation: true
---

Add the user's note to the journal, word for word. Don't rephrase it or add anything.

The note is: $ARGUMENTS

If the note above is empty, ask the user what to write and stop. Otherwise run this from the repository root, with the note between the two `DEVCREW_NOTE` lines exactly as given (the quoted delimiter keeps the shell from changing anything in it):

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" note.py . <<'DEVCREW_NOTE'
<the note>
DEVCREW_NOTE
```

Reply with one line confirming it was added.
