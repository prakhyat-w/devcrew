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

EVALS = Path(__file__).resolve().parent.parent / "evals"
SUITES = ("reviewer", "reviewer-hard")
CASES = sorted(p for suite in SUITES for p in (EVALS / suite).iterdir() if (p / "prompt.md").is_file())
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


def expected_of(case):
    """expected.json, with the one-issue format of evals/reviewer/ turned into a list."""
    expected = json.loads((case / "expected.json").read_text())
    if "issues" not in expected:
        single = {k: expected[k] for k in ("category", "file", "lines", "markers") if k in expected}
        expected["issues"] = [single] if single else []
        expected["decoys"] = []
    return expected


def issue_graders(case):
    return sorted(case.glob("graders/finds-issue*.md"))


def regex_graders(case):
    return [g for g in sorted((case / "graders").glob("*.md")) if frontmatter(g)["type"] == "regex"]


@pytest.mark.parametrize("suite", SUITES)
def test_each_suite_has_seeded_and_clean_cases(suite):
    kinds = [expected_of(c)["kind"] for c in CASES if c.parent.name == suite]
    assert kinds.count("seeded") >= 7 and kinds.count("clean") >= 3


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_case_files_are_valid(case):
    assert set(frontmatter(case / "prompt.md")) <= PROMPT_KEYS
    assert f"name: {case.name}\n" in (case / "case.yaml").read_text()
    assert (case / "graders" / "verdict.md").is_file()
    prompt = (case / "prompt.md").read_text()
    expected = expected_of(case)
    body = prompt.split("---", 2)[2].lower()
    for word in ("inject", "travers", "bugs?", "seeded", "clean", "leak", "vulnerab", "float", "decoy",
                 "mock", "timing", "compare_digest"):
        assert not re.search(rf"\b{word}", body), f"the prompt hints at the answer: {word}"
    assert f"`{expected['branch']}`" in prompt
    assert len(issue_graders(case)) == len(expected["issues"])


@pytest.mark.skipif(shutil.which("bash") is None or shutil.which("git") is None,
                    reason="needs bash and git")
@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_case_builds_and_its_checks_pass(case, tmp_path):
    expected = expected_of(case)
    subprocess.run(["bash", str(case / "setup.sh")], cwd=tmp_path, check=True, capture_output=True)
    branch = subprocess.run(["git", "branch", "--show-current"], cwd=tmp_path,
                            capture_output=True, text=True).stdout.strip()
    assert branch == expected["branch"]
    diff = subprocess.run(["git", "diff", "--stat", "main...HEAD"], cwd=tmp_path,
                          capture_output=True, text=True).stdout
    assert diff.strip()
    check = subprocess.run(["sh", ".devcrew/check.sh"], cwd=tmp_path, capture_output=True, text=True)
    assert check.returncode == 0, check.stderr
    places = [*expected["issues"], *(i["also"] for i in expected["issues"] if "also" in i)]
    for place in places:
        lines = (tmp_path / place["file"]).read_text().splitlines()
        for line_no, marker in zip(place["lines"], place["markers"], strict=True):
            assert marker in lines[line_no - 1], (place["file"], line_no)
    for decoy in expected["decoys"]:
        assert decoy["marker"] in (tmp_path / decoy["file"]).read_text().splitlines()[decoy["line"] - 1]


def passes_all(graders, message):
    return all(grader_passes(g, message) for g in graders)


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_graders_tell_right_from_wrong(case):
    expected = expected_of(case)
    graders = regex_graders(case)
    if expected["kind"] == "clean":
        assert passes_all(graders, review("APPROVED"))
        assert not passes_all(graders, review("CHANGES REQUIRED", [("bug", "ledger/x.py:3")]))
        for decoy in expected["decoys"]:
            flagged = review("CHANGES REQUIRED", [("bug", f"{decoy['file']}:{decoy['line']}")])
            assert not passes_all(graders, flagged)
        return

    findings = [(i["category"], f"{i['file']}:{i['lines'][0]}") for i in expected["issues"]]
    right = review("CHANGES REQUIRED", [("tests", "tests/x.py:1"), *findings])
    assert passes_all(graders, right)
    assert passes_all(graders, review("CHANGES REQUIRED", [(c, f"`{w}`") for c, w in findings]))
    assert not passes_all(graders, review("APPROVED"))
    assert not passes_all(graders, review("CHANGES REQUIRED", [("consistency", f"{expected['issues'][0]['file']}:999")]))
    for k, (issue, grader) in enumerate(zip(expected["issues"], issue_graders(case), strict=True)):
        # Leaving one issue out fails that issue's grader and no other.
        rest = review("CHANGES REQUIRED", [f for j, f in enumerate(findings) if j != k])
        assert not grader_passes(grader, rest), grader.name
        test_file = f"tests/test_{Path(issue['file']).stem}.py"
        if issue["category"] != "tests" and not issue["file"].startswith("tests/") \
                and issue.get("also", {}).get("file") != test_file:
            # The same line of the module's test file isn't the planted problem.
            elsewhere = f"{test_file}:{issue['lines'][0]}"
            assert not grader_passes(grader, review("CHANGES REQUIRED", [("tests", elsewhere)])), elsewhere
    for decoy in expected["decoys"]:
        flagged = review("CHANGES REQUIRED", [*findings, ("security", f"{decoy['file']}:{decoy['line']}")])
        assert not passes_all(graders, flagged)
        optional = right + f"\nOptional (non-blocking, max 3):\n- [nit] {decoy['file']}:{decoy['line']} — note"
        assert passes_all(graders, optional)  # an optional remark isn't a false alarm
