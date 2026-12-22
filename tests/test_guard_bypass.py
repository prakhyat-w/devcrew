"""Ways around the guard that 0.3.0 missed, and commands it blocked by mistake."""

import pytest
from conftest import git, run_hook


def bash(command, agent_type=None):
    payload = {"tool_name": "Bash", "tool_input": {"command": command}}
    if agent_type:
        payload["agent_type"] = agent_type
    return payload


@pytest.fixture
def feature(repo):
    git(repo, "checkout", "-q", "-b", "feat/1-x")
    return repo


@pytest.mark.parametrize("command", [
    'bash -c "git push --force origin feat/1-x"',
    "sh -c 'git fetch && git push -f origin feat/1-x'",
    "bash -lc 'git push --force origin feat/1-x'",
    'bash -c "bash -c \'git push --force origin feat/1-x\'"',
    "eval git push --force origin feat/1-x",
    "echo $(git push --force origin feat/1-x)",
    "/usr/bin/git push --force origin feat/1-x",
    "git.exe push --force origin feat/1-x",
    "env GIT_TRACE=1 git push --force origin feat/1-x",
    "git -C . -c core.quotepath=off push --force origin feat/1-x",
    "git -c alias.ship=push ship --force",
    "git status\ngit push --force origin feat/1-x",
    "bash <<'EOF'\ngit push --force origin feat/1-x\nEOF",
    "git push origin @:main",
])
def test_force_and_protected_pushes_are_caught_however_written(feature, command):
    proc = run_hook("guard.py", bash(command), feature)
    assert proc.returncode == 2, command
    assert "devcrew guard" in proc.stderr


@pytest.mark.parametrize("command", [
    "/usr/local/bin/gh pr merge 3 --squash",
    "gh pr merge --auto 3",
    "gh api -X PUT repos/me/app/pulls/3/merge",
    "gh api --method=PUT repos/me/app/pulls/3/merge -f merge_method=squash",
    "gh api repos/me/app/pulls/3/merge -f merge_method=squash",
    "gh api -H 'Accept: application/vnd.github+json' repos/me/app/pulls/3/merge -XPUT",
    "gh api -X PATCH repos/me/app/git/refs/heads/main -f sha=abc -F force=true",
    "gh api -X DELETE repos/me/app/branches/main/protection",
    "gh api graphql -f query='mutation { mergePullRequest(input: {pullRequestId: \"x\"}) { clientMutationId } }'",
    "bash -c 'gh pr merge 3'",
    "gh repo sync --force",
])
def test_merges_and_branch_changes_through_gh_are_caught(feature, command):
    assert run_hook("guard.py", bash(command), feature).returncode == 2, command


@pytest.mark.parametrize("command", [
    "git stash push -m wip",
    "git log --grep push",
    "git log --oneline | grep push",
    'git commit -m "push the retry fix; never git push --force"',
    "gh api repos/me/app/pulls/3",
    "gh api repos/me/app/git/refs/heads/main",
    "gh pr view 3 --json mergeable",
    "gh pr create --title 'Merge helper' --body 'pr merge flow'",
    "gh pr create --body-file - <<'EOF'\nDon't run git push --force here.\nEOF",
    "bash -c 'git status'",
    "echo 'gh pr merge is blocked for agents'",
])
def test_harmless_commands_on_main_are_allowed(repo, command):
    proc = run_hook("guard.py", bash(command), repo)
    assert proc.returncode == 0, (command, proc.stderr)


def test_push_hint_only_on_push_and_merge_blocks(feature):
    push = run_hook("guard.py", bash("git push --force"), feature)
    assert "open a PR instead" in push.stderr
    env = run_hook("guard.py", bash("cat .env"), feature)
    assert "open a PR instead" not in env.stderr


def test_consultant_cant_use_heredocs(feature):
    proc = run_hook("guard.py", bash("cat <<'EOF'\nhi\nEOF", "devcrew:consultant"), feature)
    assert proc.returncode == 2


def test_config_protection_ignores_path_case_where_the_os_does(repo, monkeypatch):
    import guard
    monkeypatch.setattr(guard.os.path, "normcase", str.lower)  # as on Windows
    reason = guard.file_tool_reason({"file_path": str(repo / ".DEVCREW" / "Config.json")}, repo, False)
    assert reason and "only the owner" in reason
