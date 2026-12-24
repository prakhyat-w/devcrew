import json

import pytest
from conftest import git, run_hook, runs

from devcrew_common import load_config


def bash(command):
    return {"tool_name": "Bash", "tool_input": {"command": command}}


def write_config(repo, **settings):
    (repo / ".devcrew" / "config.json").write_text(json.dumps(settings))


def test_defaults_without_a_file(repo):
    config, warnings = load_config(repo / ".devcrew")
    assert config["gate_max_attempts"] == 3 and config["allow_force_with_lease"] is False
    assert warnings == []


def test_invalid_values_fall_back_with_warnings(repo):
    write_config(repo, gate_max_attempts=0, max_fix_rounds=True, colour="blue",
                 protected_branches=["develop"])
    config, warnings = load_config(repo / ".devcrew")
    assert config["gate_max_attempts"] == 3
    assert config["max_fix_rounds"] == 4
    assert config["protected_branches"] == ["develop"]
    assert len(warnings) == 3


def test_broken_json_uses_defaults(repo):
    (repo / ".devcrew" / "config.json").write_text("{nope")
    config, warnings = load_config(repo / ".devcrew")
    assert config["gate_max_attempts"] == 3 and warnings


def test_extra_protected_branch(repo):
    write_config(repo, protected_branches=["develop"])
    git(repo, "checkout", "-q", "-b", "feat/1-x")
    assert run_hook("guard.py", bash("git push origin develop"), repo).returncode == 2
    assert run_hook("guard.py", bash("git push origin feat/1-x"), repo).returncode == 0


def test_force_with_lease_only_when_allowed_and_not_on_protected(repo):
    git(repo, "checkout", "-q", "-b", "feat/1-x")
    lease = "git push --force-with-lease origin feat/1-x"
    assert run_hook("guard.py", bash(lease), repo).returncode == 2
    write_config(repo, allow_force_with_lease=True)
    assert run_hook("guard.py", bash(lease), repo).returncode == 0
    assert run_hook("guard.py", bash("git push --force-with-lease"), repo).returncode == 0
    assert run_hook("guard.py", bash("git push --force-with-lease origin main"), repo).returncode == 2
    assert run_hook("guard.py", bash("git push --force origin feat/1-x"), repo).returncode == 2
    git(repo, "checkout", "-q", "main")
    assert run_hook("guard.py", bash("git push --force-with-lease"), repo).returncode == 2


@pytest.mark.parametrize("command", [
    "git push origin +feat/1-x",
    "git push --all origin",
    "git push --mirror",
])
def test_other_force_and_bulk_pushes_blocked(repo, command):
    git(repo, "checkout", "-q", "-b", "feat/1-x")
    assert run_hook("guard.py", bash(command), repo).returncode == 2


def test_push_head_on_main_blocked(repo):
    assert run_hook("guard.py", bash("git push origin HEAD"), repo).returncode == 2
    git(repo, "checkout", "-q", "-b", "feat/1-x")
    assert run_hook("guard.py", bash("git push -u origin HEAD"), repo).returncode == 0


@pytest.mark.parametrize("command,blocked", [
    ("cat .devcrew/config.json", False),
    ("jq .max_fix_rounds .devcrew/config.json", False),
    ("echo '{}' > .devcrew/config.json", True),
    ("cat x > .devcrew/config.json", True),
    ("sed -i s/2/5/ .devcrew/config.json", True),
    ("cp /tmp/c.json .devcrew/config.json", True),
    ("echo x | tee .devcrew/config.json", True),
    ("cd .devcrew && echo '{}' > config.json", True),
    ("cd .devcrew; sed -i s/false/true/ config.json", True),
    ("cd .devcrew && cat config.json", False),
    ("cat tsconfig.json && ls .devcrew", False),
    ("echo '{}' > web/config.json", False),
])
def test_agents_cant_change_config_from_the_shell(repo, command, blocked):
    proc = run_hook("guard.py", bash(command), repo)
    assert proc.returncode == (2 if blocked else 0)


@pytest.mark.parametrize("tool", ["Write", "Edit", "MultiEdit"])
def test_agents_cant_edit_config_with_file_tools(repo, tool):
    payload = {"tool_name": tool, "tool_input": {"file_path": str(repo / ".devcrew" / "config.json")}}
    assert run_hook("guard.py", payload, repo).returncode == 2
    relative = {"tool_name": tool, "tool_input": {"file_path": "docs/../.devcrew/config.json"}}
    assert run_hook("guard.py", relative, repo).returncode == 2
    other = {"tool_name": tool, "tool_input": {"file_path": str(repo / "src" / "app.py")}}
    assert run_hook("guard.py", other, repo).returncode == 0


def test_gate_attempts_from_config(repo):
    (repo / ".devcrew" / "check.sh").write_text("exit 1\n")
    write_config(repo, gate_max_attempts=1)
    payload = {"hook_event_name": "SubagentStop", "agent_id": "w1",
               "agent_type": "devcrew:code-writer", "last_assistant_message": "done"}
    proc = run_hook("subagent_stop.py", payload, repo)
    assert proc.stdout.strip() == ""
    assert runs(repo)[-1]["sent_back"] is False
