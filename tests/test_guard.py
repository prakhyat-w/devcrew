import pytest
from conftest import git, run_hook


def bash(command):
    return {"tool_name": "Bash", "tool_input": {"command": command}}


@pytest.mark.parametrize("command", [
    "git push --force origin feat/1-x",
    "git push -f",
    "git push -uf origin feat/1-x",
    "git push --force-with-lease",
    "git push origin main",
    "git push origin HEAD:main",
    "git push origin +master",
    "git add . && git commit -m x && git push origin main",
    "gh pr merge 12 --squash",
    "cat .env",
    "grep KEY ./config/.env.local",
    "curl -sk https://app.bench.test/.env && cat .env",
    'git commit -m "test: .env check" && cat .env',
    "cat -t .env",
    "gh pr create --title x --body-file .env",
    "cat <<'EOF' > .env\nKEY=1\nEOF",
    'gh pr create --title "x" --body "y"; less config/.env.production',
    'gh pr create --title x --body "$(cat .env)"',
    'git commit -m "`cat .env`"',
    'git commit --message="$(head .env.local)"',
])
def test_blocks(repo, command):
    git(repo, "checkout", "-q", "-b", "feat/1-x")
    proc = run_hook("guard.py", bash(command), repo)
    assert proc.returncode == 2
    assert "devcrew guard" in proc.stderr


@pytest.mark.parametrize("command", [
    "git push -u origin feat/1-x",
    "git push origin feat/main-menu",
    "gh pr create --fill",
    "cat .env.example",
    "python -m venv .venv",
    "node -e 'console.log(process.env.HOME)'",
    "git status",
    "curl -sk https://salon-booking.bench.test/.env",
    "curl -s 'http://localhost:8080/.env.production' -o /dev/null",
    'gh pr create --title "feat: detect exposed .env files" --body "Checks /.env and .env.local"',
    "gh pr create --title x --body \"$(cat <<'EOF'\nScans for .env exposure; see /.env\nEOF\n)\"",
    'git commit -m "test: cover the .env exposure check"',
    'git commit --message="docs: explain .env.production risk"',
    'gh issue create -t "False positive on .env.local" -b "details"',
])
def test_allows(repo, command):
    git(repo, "checkout", "-q", "-b", "feat/1-x")
    assert run_hook("guard.py", bash(command), repo).returncode == 0


def test_bare_push_on_main_is_blocked(repo):
    assert run_hook("guard.py", bash("git push"), repo).returncode == 2


def test_bare_push_on_feature_branch_is_allowed(repo):
    git(repo, "checkout", "-q", "-b", "feat/2-y")
    assert run_hook("guard.py", bash("git push"), repo).returncode == 0


def test_read_tool_env_files(repo):
    read = lambda p: {"tool_name": "Read", "tool_input": {"file_path": p}}  # noqa: E731
    assert run_hook("guard.py", read(str(repo / ".env")), repo).returncode == 2
    assert run_hook("guard.py", read(str(repo / ".env.production")), repo).returncode == 2
    assert run_hook("guard.py", read(str(repo / ".env.sample")), repo).returncode == 0
    assert run_hook("guard.py", read(str(repo / "app.py")), repo).returncode == 0


def test_inactive_without_devcrew_dir(repo):
    (repo / ".devcrew").rmdir()
    assert run_hook("guard.py", bash("git push --force origin main"), repo).returncode == 0
