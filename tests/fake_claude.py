#!/usr/bin/env python3
"""A stand-in for `claude -p` that the fresh-eyes harness tests run instead of a model.

It answers the way `claude -p --output-format json` does, and changes the workspace with a
task's validated patches, as FAKE_PLAN (JSON) says:

  writer       "mutant": the reference solution plus mutants/01.patch, a known bug (default)
               "reference": the reference solution
  self_review  "none" (default) or "fix": undo the bug
  verdict      what the fresh reviewer says: "CHANGES REQUIRED" (default) or "APPROVED"
  fail_review  a file path: the first review fails (like a usage limit) and creates it

Every call is logged to FAKE_STATE/calls.jsonl.
"""

import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

TASKS = Path(__file__).resolve().parent.parent / "evals" / "fresh-eyes" / "tasks"


def reply(result, session_id=None, cost=0.25):
    print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": result,
                      "session_id": session_id or str(uuid.uuid4()), "total_cost_usd": cost,
                      "num_turns": 3, "duration_ms": 1000}))


def apply(patch, reverse=False):
    args = ["git", "apply", *(["-R"] if reverse else []), str(patch)]
    subprocess.run(args, check=True, capture_output=True)


def main():
    if sys.argv[1:] == ["--version"]:
        print("9.9.9 (fake)")
        return
    args = sys.argv[1:]
    prompt = sys.stdin.read()
    plan = json.loads(os.environ.get("FAKE_PLAN", "{}"))
    state = Path(os.environ["FAKE_STATE"])
    state.mkdir(parents=True, exist_ok=True)
    resumed = args[args.index("-r") + 1] if "-r" in args else None
    role = ("reviewer" if "--agent" in args else "self-review" if prompt.startswith("Now review your own")
            else "fix" if prompt.startswith("A reviewer who") else "writer")
    with (state / "calls.jsonl").open("a") as log:
        log.write(json.dumps({"role": role, "args": args, "cwd": os.getcwd(), "resumed": resumed}) + "\n")

    if role == "writer":
        task = next(p.name for p in TASKS.iterdir() if prompt.startswith((p / "prompt.md").read_text().strip()))
        apply(TASKS / task / "reference.patch")
        if plan.get("writer", "mutant") == "mutant":
            apply(TASKS / task / "mutants" / "01.patch")
        Path("tests/test_feature.py").write_text("import unittest\n\n\nclass T(unittest.TestCase):\n"
                                                 "    def test_it(self):\n        pass\n")
        session = str(uuid.uuid4())
        (state / f"{session}.json").write_text(json.dumps({"task": task, "bug": plan.get("writer", "mutant") == "mutant"}))
        reply("Done.", session, cost=1.0)
        return

    if role == "reviewer":
        flag = plan.get("fail_review")
        if flag and not Path(flag).exists():
            Path(flag).write_text("failed once")
            print(json.dumps({"type": "result", "subtype": "error", "is_error": True,
                              "result": "Claude usage limit reached", "session_id": "x"}))
            sys.exit(1)
        verdict = plan.get("verdict", "CHANGES REQUIRED")
        reply(f"VERDICT: {verdict}\nChecks: tests pass\nMust fix:\n1. [bug] ledger/x.py:1 — wrong — fix it")
        return

    original = json.loads((state / f"{resumed}.json").read_text())
    if original["bug"] and (role == "fix" or plan.get("self_review") == "fix"):
        apply(TASKS / original["task"] / "mutants" / "01.patch", reverse=True)
    # Like Claude Code 2.1.277+, a resumed session's total counts the spend it restored.
    reply("Fixed." if role == "fix" else "Reviewed.", cost=1.0 + 0.25)


if __name__ == "__main__":
    main()
