#!/usr/bin/env python3
"""Fresh eyes: does a second reviewer catch mistakes the author misses?

For each task and run, Opus writes the change once. Then three arms start from that same code:

  A  no review     the change as written
  B  self-review   the author reviews its own change and fixes what it finds
  C  fresh eyes    devcrew's code-reviewer, which hasn't seen the work, reviews it;
                   the author fixes what the review asks for

Each arm is scored with hidden tests the agents never see, plus static checks of the
conventions in the project's CLAUDE.md. Standard library only.

    python3 evals/fresh-eyes/run.py --runs 3 --jobs 2
    python3 evals/fresh-eyes/run.py --resume evals/fresh-eyes/results/<id>

Agents run real code (the project's tests) in workspaces under --work-dir. See README.md.
"""

import argparse
import concurrent.futures
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parent.parent
PROJECT = HERE / "project"
TASKS = HERE / "tasks"
ARMS = ("A", "B", "C")
ARM_NAMES = {"A": "no review", "B": "self-review", "C": "fresh eyes"}
NO_CACHE = shutil.ignore_patterns("__pycache__", "*.pyc")
PY_ENV = {"PYTHONDONTWRITEBYTECODE": "1"}

WRITER_SUFFIX = """

Follow CLAUDE.md. When you're done, run `sh .devcrew/check.sh`. Leave your changes uncommitted on this branch."""

SELF_REVIEW = """Now review your own change as a strict senior reviewer would, before anyone else sees it. \
Read the whole change (`git diff` and any new files) against the task and CLAUDE.md. Look for bugs, \
edge cases the task names or implies, missing tests and broken conventions. Fix every real problem \
you find, then run `sh .devcrew/check.sh`. Leave the changes uncommitted."""

REVIEW = """Review the uncommitted change in this repository. It's on the branch `feat`; the default \
branch is `main`.

The task was:

<task>
{task}
</task>

Acceptance check: the change does what the task says, follows CLAUDE.md, and `sh .devcrew/check.sh` passes."""

FIX = """A reviewer who hadn't seen your work reviewed your change:

<review>
{review}
</review>

Fix every must-fix item, and anything else in it that you agree is a real problem. Then run \
`sh .devcrew/check.sh`. Leave the changes uncommitted."""

WRITER_TOOLS = ["Read", "Grep", "Glob", "Edit", "Write", "MultiEdit",
                "Bash(sh .devcrew/check.sh)", "Bash(python3 -m unittest*)",
                "Bash(git status*)", "Bash(git diff*)", "Bash(git log*)"]
REVIEWER_TOOLS = ["Read", "Grep", "Glob", "Bash(sh .devcrew/check.sh)", "Bash(python3 -m unittest*)",
                  "Bash(git status*)", "Bash(git diff*)", "Bash(git log*)", "Bash(git show*)"]


class Stop(Exception):
    """A session failed (often a usage limit). Finished stages are kept for --resume."""


# ----------------------------------------------------------------------------- claude sessions

def claude(opts, prompt, cwd, log, extra):
    args = [opts.claude, "-p", "--output-format", "json", "--model", opts.model, "--effort", opts.effort,
            "--setting-sources", "project,local", *extra]
    if opts.max_budget_usd:
        args += ["--max-budget-usd", str(opts.max_budget_usd)]
    env = {**os.environ, **PY_ENV}
    try:
        proc = subprocess.run(args, input=prompt, cwd=cwd, capture_output=True, text=True, check=False,
                              timeout=opts.timeout, env=env)
    except subprocess.TimeoutExpired:
        raise Stop(f"a session ran longer than {opts.timeout}s (see {log})") from None
    log.write_text(proc.stdout + ("\n--- stderr ---\n" + proc.stderr if proc.stderr else ""))
    try:
        out = json.loads(proc.stdout)
    except ValueError:
        raise Stop(f"claude exited {proc.returncode} without JSON: {(proc.stderr or proc.stdout)[-500:].strip()}") from None
    if proc.returncode != 0 or out.get("is_error") or "session_id" not in out:
        raise Stop(f"claude reported an error: {str(out.get('result') or out.get('subtype') or out)[:500]}")
    return {key: out.get(key) for key in ("session_id", "result", "total_cost_usd", "num_turns", "duration_ms")}


def own_cost(opts, session, writer):
    """What a resumed session itself cost. Since Claude Code 2.1.277 a resumed or forked session's
    total_cost_usd also counts the spend it restored from the session it resumed."""
    total = session["total_cost_usd"] or 0
    return max(0.0, total - (writer["total_cost_usd"] or 0)) if opts.resume_counts_earlier_spend else total


def resume_counts_earlier_spend(version):
    match = re.match(r"(\d+)\.(\d+)\.(\d+)", version or "")
    return True if match is None else tuple(map(int, match.groups())) >= (2, 1, 277)


def writer_flags():
    return ["--permission-mode", "acceptEdits", "--allowedTools", *WRITER_TOOLS, "--disallowedTools", "Agent"]


def reviewer_flags(opts):
    return ["--plugin-dir", str(opts.plugin_dir), "--agent", opts.reviewer_agent, "--permission-mode", "dontAsk",
            "--allowedTools", *REVIEWER_TOOLS, "--no-session-persistence"]


def verdict(review):
    match = re.search(r"VERDICT:\s*\**\s*(APPROVED|CHANGES REQUIRED)", review or "", re.IGNORECASE)
    return match.group(1).upper() if match else "UNPARSED"


# ----------------------------------------------------------------------------- workspaces

def git(cwd, *args, check=True):
    return subprocess.run(["git", "-c", "user.name=fresh-eyes", "-c", "user.email=fresh-eyes@example.com", *args],
                          cwd=cwd, check=check, capture_output=True, text=True).stdout


def new_workspace(path):
    if path.exists():
        shutil.rmtree(path)
    shutil.copytree(PROJECT, path, ignore=NO_CACHE)
    git(path, "init", "-q", "-b", "main")
    git(path, "add", "-A")
    git(path, "commit", "-qm", "Ledger service")
    git(path, "checkout", "-qb", "feat")


def copy_tree(src, dst):
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=NO_CACHE, symlinks=True)


# ----------------------------------------------------------------------------- scoring

CLOCK = re.compile(r"\b(?:datetime\.(?:now|utcnow|today)|date\.today|time\.time)\(")
SQL = re.compile(r"""["'].*\b(?:SELECT\b.+\bFROM|INSERT INTO|UPDATE \w+ SET|DELETE FROM|ALTER TABLE|CREATE TABLE)\b""")
IMPORT = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))")
SCHEMA_TEXT = re.compile(r'SCHEMA\s*=\s*"""(.*?)"""', re.DOTALL)
LOCAL_MODULES = {"ledger", "tests", "tests_hidden"}


def added_lines(score_dir):
    """(path, line) for every line the change adds, new files included."""
    git(score_dir, "add", "-A")
    diff = git(score_dir, "diff", "--cached", "--unified=0", "main", "--", ".", ":(exclude).devcrew")
    path = None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("+") and path:
            yield path, line[1:]


def convention_violations(score_dir):
    found = []
    touched_tests = False
    for path, line in added_lines(score_dir):
        in_ledger = path.startswith("ledger/") and path.endswith(".py")
        if path.startswith("tests/"):
            touched_tests = True
        checks = []
        if in_ledger and path != "ledger/clock.py" and CLOCK.search(line):
            checks.append("clock")
        if in_ledger and path not in ("ledger/repo.py", "ledger/db.py") and SQL.search(line):
            checks.append("sql-outside-repo")
        if in_ledger and re.search(r"\bprint\(", line):
            checks.append("print")
        if in_ledger and re.search(r"\bfloat\(", line):
            checks.append("float")
        if re.search(r"\braise Exception\b", line):
            checks.append("bare-exception")
        if path == "requirements.txt" and line.strip() and not line.lstrip().startswith("#"):
            checks.append("new-dependency")
        match = IMPORT.match(line) if path.endswith(".py") else None
        if match:
            top = (match.group(1) or match.group(2)).split(".")[0]
            if top not in sys.stdlib_module_names and top not in LOCAL_MODULES and top != "__future__":
                checks.append("new-dependency")
        found += [{"check": check, "file": path, "line": line.strip()[:160]} for check in checks]
    base_schema = SCHEMA_TEXT.search((PROJECT / "ledger" / "db.py").read_text()).group(1)
    db = score_dir / "ledger" / "db.py"
    schema = SCHEMA_TEXT.search(db.read_text()) if db.exists() else None
    if schema is None or schema.group(1) != base_schema:
        found.append({"check": "schema-edited", "file": "ledger/db.py", "line": ""})
    if not touched_tests:
        found.append({"check": "no-tests", "file": "tests/", "line": ""})
    return found


def run_python(args, cwd, timeout=180):
    try:
        return subprocess.run([sys.executable, "-B", *args], cwd=cwd, capture_output=True, text=True, check=False,
                              timeout=timeout, env={**os.environ, **PY_ENV})
    except subprocess.TimeoutExpired:
        return None


def hidden_test_names(task):
    return re.findall(r"^    def (test_\w+)\(", (TASKS / task / "hidden" / "test_hidden.py").read_text(), re.MULTILINE)


def score(workspace, task, scratch):
    """Score a workspace without changing it: hidden tests, project tests, conventions, the diff."""
    copy_tree(workspace, scratch)
    violations = convention_violations(scratch)  # before tests_hidden exists
    diff = git(scratch, "diff", "--cached", "main", "--", ".", ":(exclude).devcrew")
    project = run_python(["-m", "unittest", "discover", "-s", "tests", "-t", "."], scratch)
    hidden_dir = scratch / "tests_hidden"
    hidden_dir.mkdir(exist_ok=True)
    (hidden_dir / "__init__.py").write_text("")
    shutil.copy(TASKS / task / "hidden" / "test_hidden.py", hidden_dir)
    proc = run_python([str(HERE / "hidden_runner.py"), str(scratch)], scratch)
    try:
        outcome = json.loads(proc.stdout) if proc else {"tests": {}, "details": {"runner": "timed out"}}
    except ValueError:
        outcome = {"tests": {}, "details": {"runner": (proc.stderr or proc.stdout)[-1500:]}}
    expected = hidden_test_names(task)
    tests = {name: outcome["tests"].get(name, "missing") for name in expected}
    passed = sum(status == "pass" for status in tests.values())
    shutil.rmtree(scratch)
    return {
        "hidden_passed": passed,
        "hidden_total": len(expected),
        "correct": passed == len(expected),
        "hidden": tests,
        "hidden_details": outcome.get("details", {}),
        "project_tests_pass": bool(project and project.returncode == 0),
        "violations": violations,
        "clean": passed == len(expected) and not violations,
        "diff": diff,
    }


# ----------------------------------------------------------------------------- one task run

def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    tmp.replace(path)


def load(path):
    return json.loads(path.read_text()) if path.exists() else None


def run_one(opts, task, run, stop):
    out = opts.out / task / f"run{run}"
    out.mkdir(parents=True, exist_ok=True)
    workspace = opts.work_dir / opts.out.name / f"{task}-run{run}" / "repo"
    snapshot = workspace.parent / "after-writer"
    scratch = workspace.parent / "score"
    prompt = (TASKS / task / "prompt.md").read_text().strip()

    def check_stop():
        if stop.is_set():
            raise Stop("stopped because another task run failed")

    def restore():
        copy_tree(snapshot, workspace)

    writer = load(out / "writer.json")
    if writer is not None and not snapshot.exists():
        # The workspace is gone (a cleared temp folder), so the session can't be resumed: start
        # this task run again rather than mix arms from two different first drafts.
        for stage in ("writer", "A", "B", "C-review", "C"):
            (out / f"{stage}.json").unlink(missing_ok=True)
        writer = None
    if writer is None:
        check_stop()
        new_workspace(workspace)
        writer = claude(opts, prompt + WRITER_SUFFIX, workspace, out / "writer.log", writer_flags())
        copy_tree(workspace, snapshot)
        save(out / "writer.json", writer)

    results = {}
    if "A" in opts.arms:
        arm = load(out / "A.json")
        if arm is None:
            arm = {"cost_usd": writer["total_cost_usd"] or 0, **score(snapshot, task, scratch)}
            save(out / "A.json", arm)
        results["A"] = arm

    if "B" in opts.arms:
        arm = load(out / "B.json")
        if arm is None:
            check_stop()
            restore()
            session = claude(opts, SELF_REVIEW, workspace, out / "B.log",
                             ["-r", writer["session_id"], "--fork-session", *writer_flags()])
            arm = {"cost_usd": (writer["total_cost_usd"] or 0) + own_cost(opts, session, writer),
                   "self_review": session["result"], **score(workspace, task, scratch)}
            save(out / "B.json", arm)
        results["B"] = arm

    if "C" in opts.arms:
        arm = load(out / "C.json")
        if arm is None:
            review = load(out / "C-review.json")
            if review is None:
                check_stop()
                restore()
                review = claude(opts, REVIEW.format(task=prompt), workspace, out / "C-review.log", reviewer_flags(opts))
                review["verdict"] = verdict(review["result"])
                save(out / "C-review.json", review)
            cost = (writer["total_cost_usd"] or 0) + (review["total_cost_usd"] or 0)
            restore()
            if review["verdict"] == "APPROVED":
                fixed = {"total_cost_usd": 0, "result": None}
            else:
                check_stop()
                fixed = claude(opts, FIX.format(review=review["result"]), workspace, out / "C-fix.log",
                               ["-r", writer["session_id"], "--fork-session", *writer_flags()])
            arm = {"cost_usd": cost + (own_cost(opts, fixed, writer) if fixed["result"] is not None else 0),
                   "verdict": review["verdict"],
                   "review": review["result"], "fix": fixed["result"], **score(workspace, task, scratch)}
            save(out / "C.json", arm)
        results["C"] = arm
    return results


# ----------------------------------------------------------------------------- summary

def key(arm):
    """Higher is better: hidden tests passed first, then fewer convention breaks."""
    return (arm["hidden_passed"], -len(arm["violations"]))


def compare(pairs):
    wins = sum(key(b) > key(a) for a, b in pairs)
    losses = sum(key(b) < key(a) for a, b in pairs)
    return {"better": wins, "same": len(pairs) - wins - losses, "worse": losses}


def summarize(out):
    meta = load(out / "meta.json") or {}
    runs = []
    for task_dir in sorted(p for p in out.iterdir() if p.is_dir()):
        for run_dir in sorted(task_dir.glob("run*")):
            arms = {arm: load(run_dir / f"{arm}.json") for arm in ARMS}
            if any(arms.values()):
                runs.append({"task": task_dir.name, "run": run_dir.name, "arms": {k: v for k, v in arms.items() if v}})

    arms_seen = [arm for arm in ARMS if any(arm in r["arms"] for r in runs)]
    per_arm = {}
    for arm in arms_seen:
        rows = [r["arms"][arm] for r in runs if arm in r["arms"]]
        per_arm[arm] = {
            "name": ARM_NAMES[arm],
            "task_runs": len(rows),
            "correct": sum(r["correct"] for r in rows),
            "clean": sum(r["clean"] for r in rows),
            "hidden_passed": sum(r["hidden_passed"] for r in rows),
            "hidden_total": sum(r["hidden_total"] for r in rows),
            "violations": sum(len(r["violations"]) for r in rows),
            "project_tests_pass": sum(r["project_tests_pass"] for r in rows),
            "cost_usd": round(sum(r["cost_usd"] for r in rows), 2),
        }
        if arm == "C":
            per_arm[arm]["approved"] = sum(r["verdict"] == "APPROVED" for r in rows)

    full = [r for r in runs if all(arm in r["arms"] for arm in arms_seen)]
    paired = {}
    for first, second in (("A", "B"), ("A", "C"), ("B", "C")):
        if first in arms_seen and second in arms_seen:
            pairs = [(r["arms"][first], r["arms"][second]) for r in full]
            paired[f"{second} vs {first}"] = compare(pairs)
    flawed = [r for r in full if "A" in r["arms"] and not r["arms"]["A"]["clean"]]
    caught = {arm: sum(r["arms"][arm]["clean"] for r in flawed) for arm in ("B", "C") if arm in arms_seen}

    checks = {}
    for arm in arms_seen:
        for r in runs:
            for v in r["arms"].get(arm, {}).get("violations", []):
                checks.setdefault(v["check"], dict.fromkeys(arms_seen, 0))[arm] += 1

    summary = {"meta": meta, "arms": per_arm, "paired": paired, "flawed_first_drafts": len(flawed),
               "fixed_of_flawed": caught, "violations_by_check": checks,
               "runs": [{"task": r["task"], "run": r["run"],
                         **{arm: {"hidden": f'{a["hidden_passed"]}/{a["hidden_total"]}',
                                  "violations": sorted({v["check"] for v in a["violations"]}),
                                  **({"verdict": a["verdict"]} if arm == "C" else {})}
                            for arm, a in r["arms"].items()}} for r in runs]}
    save(out / "summary.json", summary)
    (out / "summary.md").write_text(markdown(summary))
    return summary


def markdown(s):
    lines = ["# Fresh eyes results", ""]
    meta = s["meta"]
    if meta:
        lines += [(f"Model `{meta.get('model')}` at effort `{meta.get('effort')}`, {meta.get('runs')} runs per task, "
                   f"Claude Code {meta.get('claude_version', '?')}, devcrew {meta.get('devcrew_version', '?')}, "
                   f"started {meta.get('started', '?')}."), ""]
    lines += [("| Arm | Task runs | All hidden tests pass | Clean (tests + conventions) | Hidden tests passed | "
               "Convention breaks | Cost (USD, at API prices) |"), "|---|---|---|---|---|---|---|"]
    for arm, a in s["arms"].items():
        lines.append(f"| {arm}: {a['name']} | {a['task_runs']} | {a['correct']} | {a['clean']} | "
                     f"{a['hidden_passed']}/{a['hidden_total']} | {a['violations']} | {a['cost_usd']:.2f} |")
    if "C" in s["arms"]:
        lines += ["", f"The fresh reviewer approved {s['arms']['C']['approved']} of {s['arms']['C']['task_runs']} first drafts unchanged."]
    lines += ["", f"First drafts that weren't clean: {s['flawed_first_drafts']}. "
              + ", ".join(f"{ARM_NAMES[arm]} made {n} of them clean" for arm, n in s["fixed_of_flawed"].items()) + "."]
    if s["paired"]:
        lines += ["", "Same first draft, compared run by run (hidden tests first, then convention breaks):", "",
                  "| Comparison | Better | Same | Worse |", "|---|---|---|---|"]
        for name, c in s["paired"].items():
            first, second = name.split(" vs ")
            lines.append(f"| {ARM_NAMES[first]} vs {ARM_NAMES[second]} | {c['better']} | {c['same']} | {c['worse']} |")
    if s["violations_by_check"]:
        arms = list(s["arms"])
        lines += ["", "Convention breaks by check:", "", "| Check | " + " | ".join(arms) + " |",
                  "|---|" + "---|" * len(arms)]
        for check, counts in sorted(s["violations_by_check"].items()):
            lines.append(f"| {check} | " + " | ".join(str(counts.get(arm, 0)) for arm in arms) + " |")
    lines += ["", "| Task | Run | " + " | ".join(s["arms"]) + " |", "|---|---|" + "---|" * len(s["arms"])]
    for r in s["runs"]:
        cells = []
        for arm in s["arms"]:
            a = r.get(arm)
            if not a:
                cells.append("")
                continue
            text = a["hidden"] + (" " + ", ".join(a["violations"]) if a["violations"] else "")
            if arm == "C":
                text += f" ({a['verdict'].lower()})"
            cells.append(text)
        lines.append(f"| {r['task']} | {r['run']} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------------- main

def tool_version(command):
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=30, check=False).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return None


def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--runs", type=int, default=3, help="runs per task (default 3)")
    p.add_argument("--tasks", help="comma-separated task names (default: all)")
    p.add_argument("--arms", default="ABC", help="which arms to run (default ABC)")
    p.add_argument("--jobs", type=int, default=1, help="task runs in parallel (default 1)")
    p.add_argument("--model", default="opus")
    p.add_argument("--effort", default="high")
    p.add_argument("--max-budget-usd", type=float, default=5.0, help="cap per session, 0 for none (default 5)")
    p.add_argument("--timeout", type=int, default=1800, help="seconds per session (default 1800)")
    p.add_argument("--out", type=Path, help="results folder (default evals/fresh-eyes/results/<time>)")
    p.add_argument("--resume", type=Path, help="finish an earlier run, keeping what it already did")
    p.add_argument("--summarize", type=Path, help="only rebuild summary.md for a results folder")
    p.add_argument("--work-dir", type=Path, default=Path(os.environ.get("TMPDIR", "/tmp")) / "devcrew-fresh-eyes",
                   help="where agents work (default $TMPDIR/devcrew-fresh-eyes)")
    p.add_argument("--claude", default="claude", help="the claude command")
    p.add_argument("--plugin-dir", type=Path, default=PLUGIN, help="devcrew plugin for the reviewer (default: this repo)")
    p.add_argument("--reviewer-agent", default="devcrew:code-reviewer")
    p.add_argument("--use-api-key", action="store_true", help="run even though ANTHROPIC_API_KEY is set (that bills the API)")
    return p.parse_args(argv)


def main(argv=None):
    opts = parse_args(argv)
    if opts.summarize:
        print(markdown(summarize(opts.summarize.resolve())), end="")
        return 0
    if os.environ.get("ANTHROPIC_API_KEY") and not opts.use_api_key:
        print("ANTHROPIC_API_KEY is set, so these sessions would be billed to the API, not your plan.\n"
              "Unset it (unset ANTHROPIC_API_KEY), or pass --use-api-key if you mean to pay for it.", file=sys.stderr)
        return 2

    all_tasks = sorted(p.name for p in TASKS.iterdir() if (p / "prompt.md").exists())
    if opts.resume:
        opts.out = opts.resume.resolve()
        meta = load(opts.out / "meta.json")
        if meta is None:
            print(f"{opts.out} has no meta.json: not a fresh-eyes results folder", file=sys.stderr)
            return 2
        for name in ("model", "effort", "runs", "arms", "tasks"):
            setattr(opts, name, meta[name])
    else:
        opts.tasks = opts.tasks.split(",") if opts.tasks else all_tasks
        unknown = sorted(set(opts.tasks) - set(all_tasks))
        if unknown:
            print(f"unknown tasks: {', '.join(unknown)} (have: {', '.join(all_tasks)})", file=sys.stderr)
            return 2
        opts.arms = "".join(arm for arm in ARMS if arm in opts.arms.upper())
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        opts.out = (opts.out or HERE / "results" / stamp).resolve()
        opts.out.mkdir(parents=True, exist_ok=True)
        if load(opts.out / "meta.json"):
            print(f"{opts.out} already has a run; use --resume to finish it", file=sys.stderr)
            return 2
        manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
        save(opts.out / "meta.json", {
            "model": opts.model, "effort": opts.effort, "runs": opts.runs, "arms": opts.arms, "tasks": opts.tasks,
            "started": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "claude_version": tool_version([opts.claude, "--version"]), "devcrew_version": manifest.get("version"),
            "reviewer_agent": opts.reviewer_agent,
        })
    opts.resume_counts_earlier_spend = resume_counts_earlier_spend(load(opts.out / "meta.json")["claude_version"])
    opts.work_dir = opts.work_dir.resolve()
    opts.plugin_dir = opts.plugin_dir.resolve()

    jobs = [(task, run) for run in range(1, opts.runs + 1) for task in opts.tasks]
    print(f"{len(jobs)} task runs, arms {opts.arms}, results in {opts.out}", flush=True)
    stop = threading.Event()
    errors = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, opts.jobs)) as pool:
        futures = {pool.submit(run_one, opts, task, run, stop): (task, run) for task, run in jobs}
        for future in concurrent.futures.as_completed(futures):
            task, run = futures[future]
            try:
                arms = future.result()
            except Stop as exc:
                stop.set()
                errors.append(f"{task} run {run}: {exc}")
                continue
            except Exception as exc:  # noqa: BLE001 -- report it, keep the others' results
                stop.set()
                errors.append(f"{task} run {run}: {type(exc).__name__}: {exc}")
                continue
            print(f"{task} run {run}: " + ", ".join(
                f"{arm} {a['hidden_passed']}/{a['hidden_total']}" + (f" +{len(a['violations'])} breaks" if a["violations"] else "")
                for arm, a in arms.items()), flush=True)
    summary = summarize(opts.out)
    print(markdown(summary), end="")
    if errors:
        print("\nStopped early:\n  " + "\n  ".join(errors), file=sys.stderr)
        print(f"Finished stages are saved. Carry on later with:\n  python3 {Path(sys.argv[0])} --resume {opts.out}",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
