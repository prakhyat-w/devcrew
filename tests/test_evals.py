"""Checks devcrew's reviewer benchmark cases without calling a model.

Each case must build, its checks must pass (the planted issues are ones a passing test
suite misses), the planted issue must sit on the lines the graders look for, and the
graders must pass a correct review and fail a wrong one.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

CASES_DIR = Path(__file__).resolve().parent.parent / "evals" / "reviewer"
CASES = sorted(p for p in CASES_DIR.iterdir() if (p / "prompt.md").is_file())
PROMPT_KEYS = {"schema_version", "name", "description", "tags", "plugins", "runs",
               "expected_outcome", "model", "max_turns", "timeout_seconds", "allowed_tools",
               "disallowed_tools", "append_system_prompt", "env"}


def frontmatter(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert m, f"{path} has no frontmatter"
    fields = {}
    for line in m.group(1).splitlines():
        key, _, value = line.partition(": ")
        value = value.strip()
        if value.startswith("'") and value.endswith("'"):
            value = value[1:-1].replace("''", "'")
        fields[key] = value
    return fields


def grader_passes(path, message):
    g = frontmatter(path)
    assert g["type"] == "regex"
    found = re.search(g["pattern"], message, re.M if "m" in g.get("flags", "") else 0)
    return not found if g.get("match") == "not_contains" else bool(found)


def review(verdict, findings=()):
    lines = [f"VERDICT: {verdict}", "Must fix:"]
    lines += [f"{i}. [{cat}] {where} — problem — fix" for i, (cat, where) in enumerate(findings, 1)]
    return "\n".join(lines)


def test_there_are_seeded_and_clean_cases():
    kinds = [json.loads((c / "expected.json").read_text())["kind"] for c in CASES]
    assert kinds.count("seeded") >= 10 and kinds.count("clean") >= 4


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_case_files_are_valid(case):
    assert set(frontmatter(case / "prompt.md")) <= PROMPT_KEYS
    assert f"name: {case.name}\n" in (case / "case.yaml").read_text()
    assert (case / "graders" / "verdict.md").is_file()
    prompt = (case / "prompt.md").read_text()
    expected = json.loads((case / "expected.json").read_text())
    body = prompt.split("---", 2)[2].lower()
    for word in ("inject", "travers", "bugs?", "seeded", "clean", "leak", "vulnerab"):
        assert not re.search(rf"\b{word}", body), f"the prompt hints at the answer: {word}"
    assert f"`{expected['branch']}`" in prompt


@pytest.mark.skipif(shutil.which("bash") is None or shutil.which("git") is None,
                    reason="needs bash and git")
@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_case_builds_and_its_checks_pass(case, tmp_path):
    expected = json.loads((case / "expected.json").read_text())
    subprocess.run(["bash", str(case / "setup.sh")], cwd=tmp_path, check=True, capture_output=True)
    branch = subprocess.run(["git", "branch", "--show-current"], cwd=tmp_path,
                            capture_output=True, text=True).stdout.strip()
    assert branch == expected["branch"]
    diff = subprocess.run(["git", "diff", "--stat", "main...HEAD"], cwd=tmp_path,
                          capture_output=True, text=True).stdout
    assert diff.strip()
    check = subprocess.run(["sh", ".devcrew/check.sh"], cwd=tmp_path, capture_output=True, text=True)
    assert check.returncode == 0, check.stderr
    if expected["kind"] == "seeded":
        lines = (tmp_path / expected["file"]).read_text().splitlines()
        for line_no, marker in zip(expected["lines"], expected["markers"], strict=True):
            assert marker in lines[line_no - 1]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_graders_tell_right_from_wrong(case):
    expected = json.loads((case / "expected.json").read_text())
    graders = sorted((case / "graders").glob("*.md"))
    scored = [g for g in graders if frontmatter(g)["type"] == "regex"]
    if expected["kind"] == "clean":
        right = review("APPROVED")
        wrong = review("CHANGES REQUIRED", [("bug", "shop/x.py:3")])
    else:
        where = f"{expected['file']}:{expected['lines'][0]}"
        right = review("CHANGES REQUIRED", [("tests", "tests/x.py:1"), (expected["category"], where)])
        wrong = review("CHANGES REQUIRED", [("consistency", f"{expected['file']}:999")])
        assert not all(grader_passes(g, review("APPROVED")) for g in scored)
        if expected["category"] != "tests":
            # A finding at the same line of the module's test file isn't the planted problem.
            test_file = f"tests/test_{Path(expected['file']).stem}.py:{expected['lines'][0]}"
            elsewhere = review("CHANGES REQUIRED", [("tests", test_file)])
            assert not all(grader_passes(g, elsewhere) for g in scored), test_file
        backticked = review("CHANGES REQUIRED", [(expected["category"], f"`{where}`")])
        assert all(grader_passes(g, backticked) for g in scored)
    assert all(grader_passes(g, right) for g in scored)
    assert not all(grader_passes(g, wrong) for g in scored)
