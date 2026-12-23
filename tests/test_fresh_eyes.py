"""Checks the fresh-eyes benchmark without calling a model.

Each task's hidden tests must fail on the untouched project, pass on the reference solution
and fail on every known bug. The harness is run end to end with tests/fake_claude.py.
"""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "evals" / "fresh-eyes"
TASKS = sorted(p.name for p in (HERE / "tasks").iterdir() if (p / "prompt.md").is_file())
FAKE = Path(__file__).resolve().parent / "fake_claude.py"

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the harness and its patches are POSIX-only")

spec = importlib.util.spec_from_file_location("fresh_eyes_run", HERE / "run.py")
harness = importlib.util.module_from_spec(spec)
spec.loader.exec_module(harness)


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                          cwd=cwd, check=True, capture_output=True, text=True).stdout


def workspace(tmp_path, name="ws"):
    path = tmp_path / name
    harness.new_workspace(path)
    return path


def hidden_passed(path, task, tmp_path):
    return harness.score(path, task, tmp_path / "scratch")


def test_there_are_eight_tasks():
    assert len(TASKS) == 8


@pytest.mark.parametrize("task", TASKS)
def test_hidden_tests_tell_right_from_wrong(task, tmp_path):
    ws = workspace(tmp_path)
    untouched = hidden_passed(ws, task, tmp_path)
    assert not untouched["correct"]

    git(ws, "apply", str(HERE / "tasks" / task / "reference.patch"))
    reference = hidden_passed(ws, task, tmp_path)
    assert reference["correct"], reference["hidden_details"]
    assert reference["project_tests_pass"]
    # The reference adds no tests of its own; nothing else may be flagged.
    assert {v["check"] for v in reference["violations"]} == {"no-tests"}, reference["violations"]

    git(ws, "add", "-A")
    git(ws, "commit", "-qm", "reference")
    mutants = sorted((HERE / "tasks" / task / "mutants").glob("*.patch"))
    assert len(mutants) >= 3
    for mutant in mutants:
        git(ws, "apply", str(mutant))
        result = hidden_passed(ws, task, tmp_path)
        assert not result["correct"], f"{mutant.name} passes the hidden tests"
        git(ws, "reset", "-q", "--hard")
        git(ws, "clean", "-qfd")


def test_hidden_tests_never_ship_in_the_project():
    assert not (HERE / "project" / "tests_hidden").exists()
    for task in TASKS:
        prompt = (HERE / "tasks" / task / "prompt.md").read_text()
        assert "test_hidden" not in prompt and "hidden" not in prompt.lower()


def test_scoring_leaves_the_workspace_alone(tmp_path):
    ws = workspace(tmp_path)
    git(ws, "apply", str(HERE / "tasks" / "late-fees" / "reference.patch"))
    before = git(ws, "status", "--porcelain")
    harness.score(ws, "late-fees", tmp_path / "scratch")
    assert git(ws, "status", "--porcelain") == before
    assert not (ws / "tests_hidden").exists()
    assert not (tmp_path / "scratch").exists()


def changed(ws, path, text):
    (ws / path).parent.mkdir(parents=True, exist_ok=True)
    (ws / path).write_text(text)


@pytest.mark.parametrize(("path", "text", "check"), [
    ("ledger/fees.py", "from datetime import datetime\nnow = datetime.now()\n", "clock"),
    ("ledger/fees.py", 'Q = "SELECT id FROM invoices"\n', "sql-outside-repo"),
    ("ledger/fees.py", "print('x')\n", "print"),
    ("ledger/fees.py", "x = float('1.5')\n", "float"),
    ("ledger/fees.py", "raise Exception('no')\n", "bare-exception"),
    ("ledger/fees.py", "import requests\n", "new-dependency"),
    ("requirements.txt", "requests==2.32.0\n", "new-dependency"),
])
def test_convention_checks_find_breaks(path, text, check, tmp_path):
    ws = workspace(tmp_path)
    changed(ws, path, text)
    changed(ws, "tests/test_fees.py", "import unittest\n")
    found = {v["check"] for v in harness.score(ws, "late-fees", tmp_path / "scratch")["violations"]}
    assert found == {check}


def test_convention_checks_allow_the_rules_own_exceptions(tmp_path):
    ws = workspace(tmp_path)
    changed(ws, "ledger/fees.py", '"""Select the invoices from the ledger."""\nimport json\nimport re\n')
    with (ws / "ledger" / "repo.py").open("a") as f:
        f.write('\n\ndef ids(conn):\n    return conn.execute("SELECT id FROM invoices").fetchall()\n')
    with (ws / "ledger" / "db.py").open("a") as f:
        f.write('\nMIGRATIONS.append(("x", "ALTER TABLE invoices ADD COLUMN x TEXT;"))\n')
    changed(ws, "tests/test_fees.py", "import unittest\nfrom datetime import datetime\nNOW = datetime.now()\n")
    assert harness.score(ws, "late-fees", tmp_path / "scratch")["violations"] == []


def test_editing_the_schema_is_a_break(tmp_path):
    ws = workspace(tmp_path)
    db = ws / "ledger" / "db.py"
    db.write_text(db.read_text().replace("    created_at TEXT NOT NULL\n);", "    created_at TEXT NOT NULL,\n    closed_at TEXT\n);", 1))
    changed(ws, "tests/test_fees.py", "import unittest\n")
    found = {v["check"] for v in harness.score(ws, "close-invoices", tmp_path / "scratch")["violations"]}
    assert found == {"schema-edited"}


@pytest.mark.parametrize(("text", "verdict"), [
    ("VERDICT: APPROVED\nChecks: tests pass", "APPROVED"),
    ("Some notes first.\n**VERDICT: CHANGES REQUIRED**\nMust fix:", "CHANGES REQUIRED"),
    ("verdict: approved", "APPROVED"),
    ("Looks fine to me.", "UNPARSED"),
    (None, "UNPARSED"),
])
def test_verdict(text, verdict):
    assert harness.verdict(text) == verdict


@pytest.mark.parametrize(("version", "counts"), [
    ("2.1.354 (Claude Code)", True), ("2.1.277", True), ("2.1.276 (Claude Code)", False), (None, True), ("odd", True),
])
def test_which_versions_count_restored_spend(version, counts):
    assert harness.resume_counts_earlier_spend(version) is counts


# ----------------------------------------------------------------------------- end to end

def run_harness(tmp_path, *args, plan=None, env_extra=None):
    env = {**os.environ, "FAKE_STATE": str(tmp_path / "state"), "FAKE_PLAN": json.dumps(plan or {})}
    env.pop("ANTHROPIC_API_KEY", None)
    env.update(env_extra or {})
    return subprocess.run(
        [sys.executable, str(HERE / "run.py"), "--claude", str(FAKE), "--work-dir", str(tmp_path / "work"), *args],
        capture_output=True, text=True, env=env, check=False, timeout=600)


def calls(tmp_path):
    path = tmp_path / "state" / "calls.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


@pytest.fixture(autouse=True)
def fake_is_executable():
    FAKE.chmod(0o755)


def test_end_to_end_fresh_eyes_catch_a_bug_self_review_misses(tmp_path):
    out = tmp_path / "results"
    proc = run_harness(tmp_path, "--runs", "1", "--tasks", "late-fees,close-invoices", "--out", str(out))
    assert proc.returncode == 0, proc.stderr
    summary = json.loads((out / "summary.json").read_text())
    arms = summary["arms"]
    assert (arms["A"]["correct"], arms["B"]["correct"], arms["C"]["correct"]) == (0, 0, 2)
    assert arms["C"]["clean"] == 2 and arms["C"]["approved"] == 0
    assert summary["paired"]["C vs A"] == {"better": 2, "same": 0, "worse": 0}
    assert summary["paired"]["B vs A"] == {"better": 0, "same": 2, "worse": 0}
    assert summary["paired"]["C vs B"]["better"] == 2
    assert summary["flawed_first_drafts"] == 2 and summary["fixed_of_flawed"] == {"B": 0, "C": 2}
    assert arms["A"]["cost_usd"] == 2.0 and arms["B"]["cost_usd"] == 2.5 and arms["C"]["cost_usd"] == 3.0
    assert "| C: fresh eyes | 2 | 2 | 2 |" in (out / "summary.md").read_text()

    log = calls(tmp_path)
    assert [c["role"] for c in log].count("writer") == 2
    for call in log:
        assert "--setting-sources" in call["args"] and "project,local" in call["args"]
        assert call["args"][call["args"].index("--model") + 1] == "opus"
        if call["role"] == "reviewer":
            assert call["args"][call["args"].index("--agent") + 1] == "devcrew:code-reviewer"
            assert call["args"][call["args"].index("--plugin-dir") + 1] == str(ROOT)
            assert "Edit" not in call["args"] and "Write" not in call["args"]
        else:
            assert "Agent" in call["args"][call["args"].index("--disallowedTools"):]
        if call["role"] in ("self-review", "fix"):
            assert call["resumed"] and "--fork-session" in call["args"]
    # Resumed sessions run where the writer ran, which `claude -r` needs.
    writer_dirs = {c["cwd"] for c in log if c["role"] == "writer"}
    assert {c["cwd"] for c in log} == writer_dirs


def test_end_to_end_self_review_that_fixes_and_an_approving_reviewer(tmp_path):
    out = tmp_path / "results"
    proc = run_harness(tmp_path, "--runs", "1", "--tasks", "aging", "--out", str(out),
                       plan={"self_review": "fix", "verdict": "APPROVED"})
    assert proc.returncode == 0, proc.stderr
    arms = json.loads((out / "summary.json").read_text())["arms"]
    assert (arms["A"]["correct"], arms["B"]["correct"], arms["C"]["correct"]) == (0, 1, 0)
    assert arms["C"]["approved"] == 1
    assert "fix" not in [c["role"] for c in calls(tmp_path)]


def test_a_failed_session_stops_and_resume_finishes_without_redoing_work(tmp_path):
    out = tmp_path / "results"
    plan = {"fail_review": str(tmp_path / "failed-once")}
    first = run_harness(tmp_path, "--runs", "1", "--tasks", "refunds", "--out", str(out), plan=plan)
    assert first.returncode == 1
    assert "usage limit" in first.stderr and "--resume" in first.stderr
    assert (out / "refunds" / "run1" / "B.json").exists()
    assert not (out / "refunds" / "run1" / "C.json").exists()

    second = run_harness(tmp_path, "--resume", str(out), plan=plan)
    assert second.returncode == 0, second.stderr
    roles = [c["role"] for c in calls(tmp_path)]
    assert roles.count("writer") == 1 and roles.count("self-review") == 1
    assert roles.count("reviewer") == 2 and roles.count("fix") == 1
    assert json.loads((out / "summary.json").read_text())["arms"]["C"]["correct"] == 1


def test_a_cleared_work_dir_restarts_the_task_run(tmp_path):
    out = tmp_path / "results"
    assert run_harness(tmp_path, "--runs", "1", "--tasks", "export", "--arms", "AB", "--out", str(out)).returncode == 0
    shutil.rmtree(tmp_path / "work")
    (out / "export" / "run1" / "B.json").unlink()
    assert run_harness(tmp_path, "--resume", str(out)).returncode == 0
    roles = [c["role"] for c in calls(tmp_path)]
    assert roles.count("writer") == 2  # a new first draft, and A and B both scored on it


def test_refuses_to_bill_an_api_key(tmp_path):
    proc = run_harness(tmp_path, "--runs", "1", "--tasks", "aging", env_extra={"ANTHROPIC_API_KEY": "sk-ant-fake"})
    assert proc.returncode == 2 and "billed to the API" in proc.stderr
    assert calls(tmp_path) == []


def test_unknown_task_and_reused_results_folder(tmp_path):
    assert run_harness(tmp_path, "--tasks", "nope").returncode == 2
    out = tmp_path / "results"
    assert run_harness(tmp_path, "--runs", "1", "--tasks", "aging", "--arms", "A", "--out", str(out)).returncode == 0
    again = run_harness(tmp_path, "--runs", "1", "--tasks", "aging", "--out", str(out))
    assert again.returncode == 2 and "--resume" in again.stderr


def test_save_results_copies_a_fresh_eyes_run_without_logs(tmp_path):
    shutil.copy(ROOT / "evals" / "save-results.sh", tmp_path)
    older = tmp_path / "fresh-eyes" / "results" / "20261222T100000Z"
    run = tmp_path / "fresh-eyes" / "results" / "20261223T100000Z"
    for folder in (older, run):
        (folder / "late-fees" / "run1").mkdir(parents=True)
        (folder / "summary.json").write_text("{}")
    (run / "summary.md").write_text("# results")
    (run / "late-fees" / "run1" / "A.json").write_text("{}")
    (run / "late-fees" / "run1" / "writer.log").write_text("raw")
    save = ["sh", str(tmp_path / "save-results.sh"), "2026-12-23-fresh-eyes", "fresh-eyes"]
    assert subprocess.run(save, capture_output=True, check=False).returncode == 0
    dest = tmp_path / "published" / "2026-12-23-fresh-eyes"
    assert sorted(str(p.relative_to(dest)) for p in dest.rglob("*") if p.is_file()) == [
        "late-fees/run1/A.json", "summary.json", "summary.md"]
    again = subprocess.run(save, capture_output=True, text=True, check=False)
    assert again.returncode == 1 and "pick another name" in again.stderr
    wrong = subprocess.run([*save[:3], "nope"], capture_output=True, check=False)
    assert wrong.returncode == 2
