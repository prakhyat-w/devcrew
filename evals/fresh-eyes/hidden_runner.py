"""Run one task's hidden tests against a workspace and print the outcome of each as JSON.

    python3 -B hidden_runner.py WORKSPACE

WORKSPACE must contain tests_hidden/. The harness runs this in a copy of the agent's
workspace, never in the workspace itself.
"""

import io
import json
import sys
import unittest


def outcomes(workspace):
    sys.path.insert(0, workspace)
    suite = unittest.defaultTestLoader.discover(f"{workspace}/tests_hidden", top_level_dir=workspace)
    names = [test.id().rsplit(".", 1)[-1] for test in _tests(suite)]  # running a suite empties it
    result = unittest.TestResult()
    stream = io.StringIO()
    sys.stdout, real_stdout = stream, sys.stdout  # keep stray prints out of the JSON
    try:
        suite.run(result)
    finally:
        sys.stdout = real_stdout
    status = dict.fromkeys(names, "pass")
    for test, trace in result.failures:
        status[test.id().rsplit(".", 1)[-1]] = "fail"
    for test, trace in result.errors:
        status[test.id().rsplit(".", 1)[-1]] = "error"
    details = {test.id().rsplit(".", 1)[-1]: trace[-1500:] for test, trace in result.failures + result.errors}
    return {"tests": status, "details": details}


def _tests(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _tests(item)
        else:
            yield item


if __name__ == "__main__":
    json.dump(outcomes(sys.argv[1]), sys.stdout)
