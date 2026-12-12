"""The one reader of a feature's hidden tests, used by `score` (metrics) and by `check-features` (BENCH-07 review r1, H3).

`hidden.files` are copied into the repo and `hidden.command` run with `{report}` set to an absolute path. `report` says
how to read the result: `exit` is one test (passes on exit 0), `vitest` reads `numPassedTests` and `numTotalTests`
from the JSON report. `hidden.count` is the number of tests the hidden file holds (check-features verifies it against
the reference), and it is the total every run is scored out of: a run whose hidden tests can't be read (no report, a
file that fails to import so no test is collected, a hang) is `passed/count` with nothing passed, never left out of
the arm's totals. Without a count the report's own total is all there is (and an unreadable run has none).
"""
import json
import os
import shutil


def _count(hidden):
    count = hidden.get("count")
    return count if isinstance(count, int) and not isinstance(count, bool) and count > 0 else None


def _failed_names(data):
    """The sorted names of the tests the vitest report says failed (`testResults[].assertionResults[]`), or None
    when the report doesn't list its tests."""
    suites = data.get("testResults")
    if not isinstance(suites, list):
        return None
    names, listed = set(), False
    for suite in suites:
        for test in (suite.get("assertionResults") if isinstance(suite, dict) else None) or ():
            if isinstance(test, dict):
                listed = True
                if test.get("status") == "failed":
                    names.add(str(test.get("fullName") or test.get("title")))
    return sorted(names) if listed else None


def read(feature, repo, report_path, execute, use_count=True):
    """{'passed', 'total'} (plus 'failed', the failed tests' names, when the report lists them, and 'error' when the
    run was not clean) of the hidden tests in `repo`.

    `execute(argv, cwd)` runs a command and returns its exit code, or None when it hung. With `use_count=False` the
    total is what the report says (check-features comparing it to the count)."""
    hidden = feature["hidden"]
    for dest, src in hidden["files"].items():
        target = os.path.join(repo, *dest.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(os.path.join(feature["dir"], src), target)
    if os.path.exists(report_path):
        os.remove(report_path)
    code = execute([a.replace("{report}", report_path) for a in hidden["command"]], repo)
    if hidden.get("report") != "vitest":
        return {"passed": 1 if code == 0 else 0, "total": 1}
    known = _count(hidden) if use_count else None
    try:
        with open(report_path, encoding="utf-8") as f:
            data = json.load(f)
        passed, total = int(data["numPassedTests"]), int(data["numTotalTests"])
    except (OSError, ValueError, KeyError, TypeError):
        error = "timed out" if code is None else "no report"
        return {"passed": 0, "total": known, "error": error}
    if total <= 0:
        return {"passed": 0, "total": known, "error": "no tests collected"}
    passed = max(0, min(passed, total))
    if known is not None:
        total = known
        passed = min(passed, total)
    out = {"passed": passed, "total": total}
    failed = _failed_names(data)
    if failed is not None:
        out["failed"] = failed
    if code is None or (code != 0 and passed >= total):
        # a hang, or every test passed but the run did not end clean (a crash after the report): not a full pass
        out["error"] = "timed out" if code is None else f"exit {code}"
        out["passed"] = min(passed, total - 1)
    return out
