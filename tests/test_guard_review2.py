"""Cases from the second independent review: redirections, PR bodies, the reviewer."""

import pytest
from conftest import git, run_hook

REVIEWER, CONSULTANT = "devcrew:code-reviewer", "devcrew:consultant"
PR_BODY = "gh pr create --title Env --body \"$(cat <<'EOF'\n{body}\nEOF\n)\""


def code(command, project, agent_type=None):
    payload = {"tool_name": "Bash", "tool_input": {"command": command}}
    if agent_type:
        payload["agent_type"] = agent_type
    return run_hook("guard.py", payload, project).returncode


@pytest.fixture
def feature(repo):
    git(repo, "checkout", "-q", "-b", "feat/1-x")
    return repo


@pytest.mark.parametrize("body", [
    "Adds `.env.example`; developers copy it to `.env`.",
    "Never run `git push --force` on this repo.",
    "Run `gh pr merge` only after review; `$(rm -rf /)` is an example of what not to paste.",
])
def test_code_spans_in_pr_bodies_are_text(feature, body):
    assert code(PR_BODY.format(body=body), feature) == 0, body


@pytest.mark.parametrize("command", [
    "cat > CONTRIBUTING.md <<'EOF'\nNever `git push origin main`.\nEOF",
    "git commit -F - <<'EOF'\nfeat: read .env.example, never `cat .env`\nEOF",
    "echo 'run `git push --force` and see' > notes.txt",
])
def test_quoted_text_that_never_runs_is_ignored(feature, command):
    assert code(command, feature) == 0, command


@pytest.mark.parametrize("command", [
    "git push origin 2>&1",
    "git push origin 2>/dev/null",
    "git push 2>&1 | tail -5",
    "git push -o ci.skip origin",
    "git push --push-option ci.skip origin",
])
def test_redirections_and_push_options_dont_hide_a_push_on_main(repo, command):
    assert code(command, repo) == 2, command


def test_pushing_tags_from_main_is_allowed(repo):
    assert code("git push origin --tags", repo) == 0


def test_stray_fd_digit_isnt_read_as_a_file(feature):
    assert code("cp .env.example .env 2>/dev/null", feature) == 0


@pytest.mark.parametrize("command", [
    'git commit -am "Stop reading .env in tests"',
    'git commit -m"fix .env loading"',
    'git tag -a v1 -m "drops .env support"',
    'git merge --no-ff -m "merge .env loader" feat/2-y',
    'git stash push -m "wip on .env loader"',
    "gh api repos/me/app/issues/3/comments -f body='Never commit .env'",
    'git commit -am "Document .devcrew/config.json"',
    "echo Next: git push -f",
    "printf 'gh pr merge 3\\n'",
])
def test_prose_in_any_flag_spelling_is_ignored(feature, command):
    assert code(command, feature) == 0, command


@pytest.mark.parametrize("command", [
    "git rm --cached .env",
    "git check-ignore -v .env",
    "ls -la .env*",
    "docker compose --env-file .env up -d",
    "node --env-file=.env app.js",
    "# Don't source .env here\nnpm test",
])
def test_naming_env_without_reading_it_is_allowed(feature, command):
    assert code(command, feature) == 0, command


def test_staging_env_is_blocked(feature):
    proc = run_hook("guard.py", {"tool_name": "Bash", "tool_input": {"command": "git add .env"}}, feature)
    assert proc.returncode == 2 and "staging" in proc.stderr


@pytest.mark.parametrize("command", [
    "git show HEAD:.env",
    "cat 'C:\\app\\.env'",
])
def test_env_after_colon_or_backslash_is_still_a_file(feature, command):
    assert code(command, feature) == 2, command


def test_recursive_grep_that_would_print_env_is_blocked(feature):
    assert code("grep -rn API_KEY .", feature) == 0  # no .env yet
    (feature / ".env").write_text("API_KEY=secret\n")
    assert code("grep -rn API_KEY .", feature) == 2
    assert code("grep -rn --exclude='.env*' API_KEY .", feature) == 0
    assert code("git grep -n API_KEY", feature) == 0
    assert code("grep -n API_KEY src/app.py", feature) == 0


@pytest.mark.parametrize("command", [
    "cp templates/config.json .devcrew/",
    "rm -rf .devcrew",
    "mv .devcrew /tmp/off",
])
def test_devcrew_folder_cant_be_replaced_or_removed(feature, command):
    assert code(command, feature) == 2, command


def test_a_path_too_long_to_check_doesnt_crash_the_hook(feature):
    # Python 3.13 raises ENAMETOOLONG here and 3.14 returns False; neither may crash.
    proc = run_hook("guard.py", {"tool_name": "Write",
                                 "tool_input": {"file_path": f"/{'a' * 300}/.env", "content": "x"}}, feature)
    assert proc.returncode in (0, 2) and "Traceback" not in proc.stderr


def test_a_path_that_cant_be_checked_counts_as_an_existing_env(feature, monkeypatch):
    import guard

    def unreadable(self):
        raise OSError(36, "File name too long")
    monkeypatch.setattr(guard.Path, "exists", unreadable)
    assert guard.overwrite_env_reason(["/somewhere/.env"], feature)


def test_graphql_reads_are_allowed(feature):
    query = "gh api graphql -f query='{ repository(owner:\"me\", name:\"app\") { branchProtectionRules(first: 5) { nodes { pattern } } } }'"
    assert code(query, feature) == 0


@pytest.mark.parametrize("command", [
    'grep -rn "unlink" src/',
    "git grep -n truncate",
    'grep -rn "rm" scripts/',
    "git worktree list",
    "git -C /tmp/copy checkout main",
    "pytest -k rm -q",
])
def test_reviewer_can_search_for_dangerous_words(feature, command):
    assert code(command, feature, REVIEWER) == 0, command


@pytest.mark.parametrize("command", [
    'bash -c "git checkout main"',
    "sh -c 'git stash'",
    "echo $(git stash)",
    "find . -name '*.pyc' -delete",
    "find . -name '*.tmp' -exec rm {} +",
    "sed -i 's/a/b/' src/app.py",
    "mv src/a.py src/b.py",
    "pytest | tee review.log",
    "sudo rm -rf build",
    "xargs rm < files.txt",
])
def test_reviewer_writes_are_caught_however_written(feature, command):
    assert code(command, feature, REVIEWER) == 2, command


@pytest.mark.parametrize("command", [
    "cat $HOME/.config/gh/hosts.yml",
    "cat ${HOME}/.ssh/id_ed25519",
])
def test_consultant_cant_use_variables(feature, command):
    assert code(command, feature, CONSULTANT) == 2, command


def test_consultant_glob_stays_inside_the_project(feature):
    payload = {"tool_name": "Glob", "tool_input": {"pattern": "/root/.ssh/*"}, "agent_type": CONSULTANT}
    assert run_hook("guard.py", payload, feature).returncode == 2
    payload["tool_input"] = {"pattern": "src/**/*.py"}
    assert run_hook("guard.py", payload, feature).returncode == 0


def test_interpreter_elsewhere_on_the_line_doesnt_make_a_heredoc_run(feature):
    command = "command -v python3 >/dev/null && cat > notes.md <<'EOF'\nSee .env and `git push -f`\nEOF"
    assert code(command, feature) == 0


def test_line_continuations_are_one_command(feature):
    assert code("git push \\\n  --force origin feat/1-x", feature) == 2
    assert code("gh pr create \\\n  --title 'Env' \\\n  --body 'copy .env.example'", feature) == 0


def test_shell_keywords_and_narrow_greps_are_fine(feature):
    (feature / ".env").write_text("API_KEY=secret\n")
    (feature / "src").mkdir()
    assert code("if [ -f .env ]; then echo present; fi", feature) == 0
    assert code("grep -rn 'TODO' src/ --include=*.py", feature) == 0
    assert code("grep -rn TODO src/", feature) == 0
    assert code("grep -rn TODO --include=*.py .", feature) == 0
    assert code("if true; then cat .env; fi", feature) == 2
