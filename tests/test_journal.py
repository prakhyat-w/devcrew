import subprocess
import sys

from conftest import SCRIPTS, git, run_hook, runs

REVIEW = (
    "VERDICT: CHANGES REQUIRED\nChecks: tests pass, lint pass, types n.a.\nMust fix:\n"
    "1. [bug] app.py:3 — off by one — use <=\n"
    "2. [slop] app.py:9 — unused helper — delete it\n"
    "Optional (non-blocking, max 3):\n- rename x\n"
)


def journal(project):
    path = project / ".devcrew" / "journal.md"
    return path.read_text() if path.exists() else ""


def reviewer(message):
    return {"agent_id": "r1", "agent_type": "devcrew:code-reviewer", "last_assistant_message": message}


def writer():
    return {"agent_id": "w1", "agent_type": "devcrew:code-writer"}


def test_review_findings_are_written_in_full(repo):
    git(repo, "checkout", "-q", "-b", "feat/2-login")
    run_hook("subagent_stop.py", reviewer(REVIEW), repo)
    text = journal(repo)
    assert text.startswith("# devcrew journal")
    assert "`feat/2-login` · Review: CHANGES REQUIRED" in text
    assert "1. [bug] app.py:3 — off by one — use <=" in text
    assert "2. [slop] app.py:9" in text
    assert "rename x" not in text  # optional suggestions stay out


def test_approved_review_has_no_items(repo):
    run_hook("subagent_stop.py", reviewer("VERDICT: APPROVED\nMust fix:\nOptional:\n- 1. tidy"), repo)
    assert "Review: APPROVED" in journal(repo)
    assert "tidy" not in journal(repo)


def test_gate_send_back_and_pass_are_journaled(repo):
    check = repo / ".devcrew" / "check.sh"
    check.write_text("echo 'FAILED test_login'; exit 1\n")
    run_hook("subagent_stop.py", writer(), repo)
    check.write_text("echo ok\n")
    run_hook("subagent_stop.py", writer(), repo)
    text = journal(repo)
    assert "Test gate sent the writer back (attempt 1 of 3)" in text
    assert "FAILED test_login" in text
    assert "Writer finished: checks passed" in text


def test_header_written_once(repo):
    for _ in range(3):
        run_hook("subagent_stop.py", reviewer("VERDICT: APPROVED"), repo)
    assert journal(repo).count("# devcrew journal") == 1


def pr_payload(command, response):
    return {"tool_name": "Bash", "tool_input": {"command": command}, "tool_response": response}


def test_pr_created_is_logged_with_title(repo):
    git(repo, "checkout", "-q", "-b", "feat/3-api")
    cmd = 'gh pr create --title "feat: add API" --body "x"'
    response = {"stdout": "https://github.com/me/app/pull/7\n", "stderr": ""}
    run_hook("pr_log.py", pr_payload(cmd, response), repo)
    assert "`feat/3-api` · PR opened: feat: add API — https://github.com/me/app/pull/7" in journal(repo)


def test_pr_log_ignores_other_commands_and_failures(repo):
    run_hook("pr_log.py", pr_payload("git status", {"stdout": ""}), repo)
    run_hook("pr_log.py", pr_payload("gh pr create --fill", {"stderr": "error: no commits"}), repo)
    assert journal(repo) == ""


def run_note(repo, text):
    return subprocess.run([sys.executable, str(SCRIPTS / "note.py"), str(repo)],
                          input=text, capture_output=True, text=True)


def test_note_is_appended_verbatim(repo):
    proc = run_note(repo, "I had to fix the migration myself. $HOME `stays` as typed\n")
    assert proc.returncode == 0
    text = journal(repo)
    assert "Your note" in text and "$HOME `stays` as typed" in text


def test_empty_note_and_missing_devcrew_fail(repo, tmp_path_factory):
    assert run_note(repo, "  \n").returncode == 1
    elsewhere = tmp_path_factory.mktemp("plain")
    assert run_note(elsewhere, "hi").returncode == 1


def test_journal_inactive_without_devcrew_dir(repo):
    (repo / ".devcrew").rmdir()
    run_hook("pr_log.py", pr_payload("gh pr create --fill", {"stdout": "https://github.com/a/b/pull/1"}), repo)
    run_hook("subagent_stop.py", reviewer(REVIEW), repo)
    assert not (repo / ".devcrew").exists()


TYPED_REVIEW = """VERDICT: CHANGES REQUIRED
Checks: tests pass, lint pass, types pass
Must fix:
1. [bug] src/users.py:12 — returns Optional[User] but callers assume a User — handle None
2. [tests] tests/test_users.py:1 — no test for a missing user — add one
**Optional** (non-blocking, max 3):
- [slop] src/users.py:30 — rename tmp
"""


def test_optional_in_a_finding_doesnt_cut_the_must_fix_list(repo):
    payload = {"hook_event_name": "SubagentStop", "agent_id": "r1",
               "agent_type": "devcrew:code-reviewer", "last_assistant_message": TYPED_REVIEW}
    run_hook("subagent_stop.py", payload, repo)
    assert runs(repo)[-1]["findings"] == ["bug", "tests"]
    journal = (repo / ".devcrew" / "journal.md").read_text()
    assert "handle None" in journal and "add one" in journal
    assert "rename tmp" not in journal


def test_existing_pr_url_on_stderr_isnt_logged_as_new(repo):
    response = {"stdout": "", "stderr": "a pull request for branch \"feat/1-x\" already exists:\n"
                                       "https://github.com/me/app/pull/7\n"}
    run_hook("pr_log.py", pr_payload("gh pr create --fill; echo done", response), repo)
    assert not (repo / ".devcrew" / "journal.md").exists()
