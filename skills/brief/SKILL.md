---
name: brief
description: Have devcrew's consultant draft a new project brief or update the existing one, with research on the space, safety requirements and engineering standards. Only the owner runs it.
argument-hint: "[the idea, or what to change in the brief]"
disable-model-invocation: true
context: fork
agent: devcrew:consultant
background: false
allowed-tools: Bash(sh *consult_context.py*)
---

The project owner wants the project brief written or updated. The brief is what the coordinator plans from, so it has to be specific enough to build from without guessing.

## What the owner asked for
$ARGUMENTS

!`sh "${CLAUDE_PLUGIN_ROOT}/scripts/run.sh" consult_context.py .`

## Your task
If the context above says this repository has no .devcrew/ folder, stop and tell the owner to run /devcrew:init first: devcrew's guardrails only apply where it's set up.

1. Read `docs/OWNER.md`, then the existing brief if there is one, `docs/PLAN.md`, `CLAUDE.md` and the journal. Work out what has already been decided, including decisions recorded in PLAN.md that the brief doesn't reflect yet.
2. If the brief exists and appears under "Uncommitted changes" above, stop and reply asking the owner to commit it first, so your edits can be reviewed as a diff.
3. Research what the brief depends on: similar products and how they fall short, the libraries and services it would use (check current versions and licenses against official sources), and the risks specific to this kind of project.
4. Write the brief to `docs/BRIEF.md` (or update `BRIEF.md` if that's where it already lives). Cover:
   - the goal, who it's for, and what makes it different
   - scope for the first version, and what is explicitly out of scope
   - safety and security requirements, with the reasons for each
   - engineering standards: language and versions, dependency and license rules, tests, CI, docs
   - the stack, with a one-line reason for each choice
   - milestones, each one shippable, with an acceptance check
   - a definition of done
   Keep it as short as it can be while still answering the questions the coordinator would otherwise have to guess at. When updating, change only what needs to change.
5. Put anything you need from the owner under `## Open questions for the owner` at the top of the brief, each with your recommended answer, so they can run /devcrew:brief again with their answers.

Reply with exactly this, and nothing before it:
```
BRIEF UPDATED: <path>
Changes: <3-6 bullets>
Open questions: <count, or none>
Sources: <the main URLs you relied on>
```
