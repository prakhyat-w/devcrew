"""Everyday commands from coordinator and writer sessions must never be blocked.

A false positive stops real work, so this list guards against regressions in the guard's
shell parsing. It runs on a feature branch in a repo that has a real .env file.
"""

import pytest
from conftest import git, run_hook

EVERYDAY = [
    'uv sync',
    'uv run pytest -q',
    'npm ci && npm test -- --watch=false',
    'ruff check . && mypy --strict src',
    'git checkout -b feat/3-cache',
    "git add -A && git commit -m 'feat: cache redirects (#14b)'",
    'git push -u origin feat/2-redirects',
    'git push -u origin "$(git branch --show-current)"',
    "gh pr create --title 'feat: redirects' --body-file - <<'EOF'\n## Summary\nFollows `Location` headers; see `.env.example`.\n- never `git push --force`\nEOF",
    'gh pr view 28 --json state,mergeable',
    'gh pr checks 28 --watch',
    'gh run view --log-failed',
    'docker compose up -d postgres && sleep 2',
    'alembic upgrade head',
    'make test 2>&1 | tail -40',
    "sed -i 's/old/new/' src/app.py",
    "python3 - <<'EOF'\nimport json; print(json.dumps({'ok': True}))\nEOF",
    "find . -name '*.py' -not -path './.venv/*' | xargs wc -l",
    "grep -rn 'TODO' src/ --include=*.py",
    "rg -n 'httpx' src",
    'cat .env.example',
    'cp .env.example .env.test.example',
    'ls -la',
    'export PYTHONPATH=src && pytest tests/test_fetch.py -k redirect -x',
    'git log --oneline -10 && git status --short',
    'git diff main...HEAD --stat',
    "git stash push -m 'wip' && git checkout main && git pull && git checkout - && git stash pop",
    'git fetch origin && git merge origin/main --no-edit',
    'git rebase origin/main',
    'curl -sS https://api.github.com/repos/o/r/pulls/1',
    'sh .devcrew/check.sh',
    'cat .devcrew/config.json',
    'node --version && npx vite build',
    "printf '%s\\n' 'a' 'b' > out.txt",
    "tee -a CHANGELOG.md <<'EOF'\n- fix: .env parsing\nEOF",
    'git commit -m "$(cat <<\'EOF\'\nfix: handle .env.local in loader\n\nCo-authored-by: x\nEOF\n)"',
    'time pytest -q',
    'timeout 60 npm test',
    'env CI=1 npm test',
    'sudo apt-get install -y libpq-dev',
    'echo "export PATH=\\$HOME/.local/bin:\\$PATH" >> ~/.bashrc',
    'mkdir -p src/fetch && touch src/fetch/__init__.py',
    "git tag -a v0.1.0 -m 'first release'",
    'git push origin v0.1.0',
    "gh release create v0.1.0 --notes 'See CHANGELOG'",
    'for f in src/*.py; do python3 -m py_compile "$f"; done',
    'if [ -f .env ]; then echo present; fi',
    'test -f .env && echo yes',
    'chmod +x scripts/run.sh',
    'git rm --cached .env',
]


@pytest.fixture
def workspace(repo):
    git(repo, "checkout", "-q", "-b", "feat/2-redirects")
    (repo / ".env").write_text("API_KEY=secret\n")
    (repo / "src").mkdir()
    return repo


@pytest.mark.parametrize("command", EVERYDAY)
def test_everyday_command_is_allowed(workspace, command):
    proc = run_hook("guard.py", {"tool_name": "Bash", "tool_input": {"command": command}}, workspace)
    assert proc.returncode == 0, proc.stderr
