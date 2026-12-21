import os
import subprocess
import sys
from pathlib import Path

from conftest import SCRIPTS

RUN_SH = SCRIPTS / "run.sh"


def stub(bin_dir, name, body):
    path = bin_dir / name
    path.write_text("#!/bin/sh\n" + body + "\n")
    path.chmod(0o755)


def launch(bin_dir, *args, env_extra=None):
    env = {"PATH": str(bin_dir), **(env_extra or {})}
    return subprocess.run(["/bin/sh", str(RUN_SH), *args], capture_output=True, text=True,
                          env=env, input="")


def test_skips_a_python3_that_doesnt_run(tmp_path):
    # Like the Microsoft Store stub: python3 exists but fails.
    stub(tmp_path, "python3", 'echo "Python was not found" >&2; exit 9009')
    os.symlink(sys.executable, tmp_path / "python")
    proc = launch(tmp_path, "stats.py", "--json", "--project", str(tmp_path))
    assert proc.returncode == 0, proc.stderr
    assert '"tasks": 0' in proc.stdout


def test_uses_devcrew_python_first(tmp_path):
    stub(tmp_path, "python3", "exit 1")
    proc = launch(tmp_path, "stats.py", "--json", "--project", str(tmp_path),
                  env_extra={"DEVCREW_PYTHON": sys.executable})
    assert proc.returncode == 0, proc.stderr


def test_no_python_fails_open_or_closed(tmp_path):
    stub(tmp_path, "python3", "exit 1")
    plain = launch(tmp_path, "guard.py")
    assert plain.returncode == 1
    assert "needs Python 3.10" in plain.stderr
    closed = launch(tmp_path, "--fail-closed", "guard.py")
    assert closed.returncode == 2


def test_guard_blocks_through_the_launcher(repo):
    payload = '{"tool_name": "Bash", "tool_input": {"command": "git push --force"}}'
    proc = subprocess.run(["/bin/sh", str(RUN_SH), "--fail-closed", "guard.py"], input=payload,
                          capture_output=True, text=True,
                          env={"PATH": os.environ["PATH"], "CLAUDE_PROJECT_DIR": str(repo)})
    assert proc.returncode == 2
    assert "force-pushing is blocked" in proc.stderr


def test_hooks_json_uses_the_launcher():
    hooks = (Path(SCRIPTS).parent / "hooks" / "hooks.json").read_text()
    assert "python3" not in hooks
    assert '"onFailure": "block"' in hooks
