---
name: init
description: Set up the current repository for devcrew (quality gate script, CLAUDE.md, default coordinator agent, .gitignore entries).
disable-model-invocation: true
---

Set up this repository for devcrew.

1. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/init_project.py" .` from the repository root and show the user its output.
2. Tell the user, in a few lines:
   - Fill in the one-line project description in `CLAUDE.md`. The test/lint commands in `.devcrew/check.sh` can wait: the coordinator's first task sets them up.
   - Commit these files to the default branch themselves (`git add . && git commit -m "Set up devcrew" && git push`), because devcrew's agents are blocked from pushing to it.
   - Start a **new** session so it opens as the coordinator, then give it the brief. A brief that ends with "write docs/PLAN.md and stop so I can review it" gets them the plan first.
