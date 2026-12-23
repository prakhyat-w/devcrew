import json

from conftest import git, run_hook, runs

FAILING_CHECK = "echo 'FAILED test_login'; exit 1\n"
PASSING_CHECK = "echo ok\n"


def writer_stop(agent_id="w1", transcript=None):
    return {
        "hook_event_name": "SubagentStop", "session_id": "s1", "agent_id": agent_id,
        "agent_type": "devcrew:code-writer", "agent_transcript_path": transcript,
        "stop_hook_active": False, "last_assistant_message": "done",
    }


def reviewer_stop(message, agent_id="r1"):
    return {
        "hook_event_name": "SubagentStop", "session_id": "s1", "agent_id": agent_id,
        "agent_type": "devcrew:code-reviewer", "last_assistant_message": message,
    }


def test_gate_sends_writer_back_then_gives_up(repo):
    (repo / ".devcrew" / "check.sh").write_text(FAILING_CHECK)
    for attempt in (1, 2):
        proc = run_hook("subagent_stop.py", writer_stop(), repo)
        decision = json.loads(proc.stdout)
        assert decision["decision"] == "block"
        assert f"attempt {attempt} of 3" in decision["reason"]
        assert "FAILED test_login" in decision["reason"]
    final = run_hook("subagent_stop.py", writer_stop(), repo)
    assert final.stdout.strip() == ""
    assert [r["sent_back"] for r in runs(repo)] == [True, True, False]
    assert not list((repo / ".devcrew" / "state").iterdir())


def test_gate_pass_resets_attempts(repo):
    check = repo / ".devcrew" / "check.sh"
    check.write_text(FAILING_CHECK)
    run_hook("subagent_stop.py", writer_stop(), repo)
    check.write_text(PASSING_CHECK)
    assert run_hook("subagent_stop.py", writer_stop(), repo).stdout.strip() == ""
    check.write_text(FAILING_CHECK)
    proc = run_hook("subagent_stop.py", writer_stop(), repo)
    assert "attempt 1 of 3" in json.loads(proc.stdout)["reason"]


def test_writer_log_has_branch_diff_and_tokens(repo, tmp_path_factory):
    git(repo, "checkout", "-q", "-b", "feat/1-login")
    (repo / "app.py").write_text("print('hi')\nprint('login')\n")
    (repo / "new.py").write_text("a = 1\nb = 2\n")
    (repo / ".devcrew" / "runs.jsonl").write_text("")  # devcrew's own files don't count
    transcript = tmp_path_factory.mktemp("transcripts") / "agent.jsonl"
    msg = {"id": "m1", "model": "claude-sonnet-5-5",
           "usage": {"input_tokens": 100, "cache_read_input_tokens": 50, "output_tokens": 20}}
    # The same message written twice (streaming) must count once.
    transcript.write_text("\n".join(json.dumps({"message": msg}) for _ in range(2)) + "\nnot json\n")
    run_hook("subagent_stop.py", writer_stop(transcript=str(transcript)), repo)
    entry = runs(repo)[0]
    assert entry["branch"] == "feat/1-login"
    assert entry["gate"] == "skipped"
    assert entry["diff"] == {"files": 2, "insertions": 3, "deletions": 0}
    assert entry["tokens"] == {"input": 100, "cache_write": 0, "cache_read": 50, "output": 20}
    assert entry["model"] == "claude-sonnet-5-5"


def test_reviewer_verdict_and_categories(repo):
    message = (
        "VERDICT: CHANGES REQUIRED\nChecks: tests pass, lint pass, types n.a.\nMust fix:\n"
        "1. [bug] app.py:3 — off by one — use <=\n"
        "2. [Slop] app.py:9 — unused helper — delete it\n"
        "Optional (non-blocking, max 3):\n- 3. [style] rename x\n"
    )
    run_hook("subagent_stop.py", reviewer_stop(message), repo)
    entry = runs(repo)[0]
    assert entry["verdict"] == "CHANGES REQUIRED"
    assert entry["findings"] == ["bug", "slop"]


def test_reviewer_without_verdict_is_unknown(repo):
    run_hook("subagent_stop.py", reviewer_stop("Looks fine to me."), repo)
    assert runs(repo)[0]["verdict"] == "UNKNOWN"


def test_inactive_without_devcrew_dir(repo):
    (repo / ".devcrew").rmdir()
    proc = run_hook("subagent_stop.py", writer_stop(), repo)
    assert proc.returncode == 0 and proc.stdout == ""
    assert not (repo / ".devcrew").exists()


def test_gate_reports_a_missing_shell_instead_of_crashing(repo, monkeypatch):
    import subagent_stop

    def no_shell(*args, **kwargs):
        raise FileNotFoundError("sh")
    (repo / ".devcrew" / "check.sh").write_text("exit 0\n")
    monkeypatch.setattr(subagent_stop.subprocess, "run", no_shell)
    gate, output = subagent_stop.run_check(repo, repo / ".devcrew", 30)
    assert gate == "fail" and "couldn't run" in output


REVIEW_TEXT = "VERDICT: CHANGES REQUIRED\nChecks: pass\nMust fix:\n1. [bug] a.py:3 — off by one — fix it\n"


def assistant(msg_id, *blocks):
    return json.dumps({"type": "assistant", "message": {"id": msg_id, "role": "assistant", "content": list(blocks)}})


def text(value):
    return {"type": "text", "text": value}


def test_review_read_from_transcript_when_the_reply_is_missing(repo, tmp_path_factory):
    transcript = tmp_path_factory.mktemp("transcripts") / "reviewer.jsonl"
    transcript.write_text("\n".join([
        assistant("m1", text("Let me look at the diff."), {"type": "tool_use", "name": "Bash", "input": {}}),
        json.dumps({"type": "user", "message": {"role": "user", "content": "tool output VERDICT: APPROVED"}}),
        # Streaming writes one message as several records with the same id.
        assistant("m2", text("VERDICT: CHANGES REQUIRED\nChecks: pass")),
        assistant("m2", text("VERDICT: CHANGES REQUIRED\nChecks: pass"), text("Must fix:\n1. [bug] a.py:3 — off by one")),
        "not json",
    ]) + "\n")
    for missing in ("", None):
        event = {**reviewer_stop(missing), "agent_transcript_path": str(transcript)}
        run_hook("subagent_stop.py", event, repo)
    assert [(r["verdict"], r["findings"], r.get("reply_missing")) for r in runs(repo)] == \
        [("CHANGES REQUIRED", ["bug"], None)] * 2
    assert "1. [bug] a.py:3" in (repo / ".devcrew" / "journal.md").read_text()


def test_hook_reply_wins_over_the_transcript(repo, tmp_path_factory):
    transcript = tmp_path_factory.mktemp("transcripts") / "reviewer.jsonl"
    transcript.write_text(assistant("m1", text("VERDICT: APPROVED")) + "\n")
    run_hook("subagent_stop.py", {**reviewer_stop(REVIEW_TEXT), "agent_transcript_path": str(transcript)}, repo)
    assert runs(repo)[-1]["verdict"] == "CHANGES REQUIRED"


def test_no_reply_anywhere_is_marked(repo):
    run_hook("subagent_stop.py", {**reviewer_stop(None), "agent_transcript_path": "/nonexistent.jsonl"}, repo)
    assert (runs(repo)[-1]["verdict"], runs(repo)[-1]["reply_missing"]) == ("UNKNOWN", True)
