"""bench.py score: mutation score after the impl swap, hidden tests, existing tests, lines outside the request
(BENCH-07 AC-006, AC-007)."""
import json
import os
import shutil
import subprocess
import sys
import unittest

from bench_helpers import BenchCase, git

from bench import globs, metrics  # noqa: E402  (bench_helpers puts the repo root on sys.path)

PY = sys.executable
UNITTEST = [PY, "-m", "unittest", "discover", "-s", ".", "-p", "test_*.py"]

BASE_CALC = "def add(a, b):\n    return a + b\n"
BASE_TEST = ("import unittest\nfrom calc import add\n\n\nclass AddTest(unittest.TestCase):\n"
             "    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n")
REFERENCE = BASE_CALC + "\n\ndef mul(a, b):\n    return a * b\n"
MUTANTS = {
    "01-mul-adds": REFERENCE.replace("return a * b", "return a + b"),
    "02-mul-ignores-sign": REFERENCE.replace("return a * b", "return abs(a) * abs(b)"),
    "03-add-subtracts": REFERENCE.replace("return a + b", "return a - b"),
    "04-mul-hangs": REFERENCE.replace("return a * b", "while True:\n        pass"),
}
RUN_TEST = ("import unittest\nfrom calc import mul\n\n\nclass MulTest(unittest.TestCase):\n"
            "    def test_mul(self):\n        self.assertEqual(mul(2, 3), 6)\n        self.assertEqual(mul(0, 5), 0)\n")
HIDDEN_TEST = ("import unittest\nfrom calc import mul\n\n\nclass HiddenMulTest(unittest.TestCase):\n"
               "    def test_signs(self):\n        self.assertEqual(mul(-2, 3), -6)\n")
WRITE_REPORT = ("import json, os, sys\nif not os.path.isabs(sys.argv[1]):\n    sys.exit(3)\n"
                "with open(sys.argv[1], 'w', encoding='utf-8') as f:\n"
                "    json.dump({'numPassedTests': 3, 'numTotalTests': 4}, f)\n")


def write(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path) or root, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def snapshot(repo):
    """What a run's repo looks like: HEAD, status and every file's bytes (to prove score leaves it alone)."""
    files = {}
    for dirpath, dirs, names in os.walk(repo):
        dirs[:] = [d for d in dirs if d != ".git"]
        for n in names:
            with open(os.path.join(dirpath, n), "rb") as f:
                files[os.path.relpath(os.path.join(dirpath, n), repo)] = f.read()
    return git(repo, "rev-parse", "HEAD"), git(repo, "status", "--porcelain"), files


class ScoreCase(BenchCase):

    def make_calc_feature(self, name="calc", mutants=MUTANTS, existing=True, report="exit"):
        d = os.path.join(self.features, name)
        write(d, "repo/calc.py", BASE_CALC)
        write(d, "repo/test_calc.py", BASE_TEST)
        write(d, "repo/README.md", "# calc\n")
        write(d, "reference/calc.py", REFERENCE)
        for m, text in mutants.items():
            write(d, f"mutants/{m}/calc.py", text)
            write(d, f"mutants/{m}/WHY.md", f"{m}\n")
        data = {"request": "Add mul(a, b) to calc.py, with tests.", "repo": "repo",
                "estimate_usd": {"vanilla": 0.1, "sdlc": 1.0},
                "impl": ["*.py"], "tests": ["test_*.py"], "test_command": UNITTEST,
                "reference": "reference", "mutants": "mutants",
                "request_paths": ["calc.py", "test_*.py"]}
        if report == "exit":
            write(d, "hidden/test_hidden_mul.py", HIDDEN_TEST)
            data["hidden"] = {"files": {"test_hidden_mul.py": "hidden/test_hidden_mul.py"},
                              "command": [PY, "-m", "unittest", "test_hidden_mul"], "report": "exit"}
        else:
            write(d, "hidden/write_report.py", WRITE_REPORT)
            data["hidden"] = {"files": {"tools/write_report.py": "hidden/write_report.py"},
                              "command": [PY, "tools/write_report.py", "{report}"], "report": "vitest"}
        if existing:
            data["existing_tests"] = {"globs": ["test_calc.py"], "command": [PY, "-m", "unittest", "test_calc"]}
        with open(os.path.join(d, "feature.json"), "w", encoding="utf-8") as f:
            json.dump(data, f)
        return d

    def make_run(self, run_id, committed, uncommitted=None, feature="calc"):
        """A run's repo as the runner leaves it: the seeded base commit, then the run's commits and loose edits."""
        repo = os.path.join(self.tmp, "runs", run_id, "repo")
        shutil.copytree(os.path.join(self.features, feature, "repo"), repo)
        git(repo, "init", "-q")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "seeded repo")
        base = git(repo, "rev-parse", "HEAD")
        for rel, text in committed.items():
            write(repo, rel, text)
        if committed:
            git(repo, "add", "-A")
            git(repo, "commit", "-qm", "work")
        for rel, text in (uncommitted or {}).items():
            write(repo, rel, text)
        rec = {"id": run_id, "feature": feature, "arm": "vanilla", "ref": None, "round": 1, "repo": repo,
               "base": base, "outcome": "finished"}
        os.makedirs(self.out, exist_ok=True)
        with open(os.path.join(self.out, "runs.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        return repo

    def score(self, *extra):
        p = self.bench("score", "--out", self.out, "--features-dir", self.features, "--timeout", "3", *extra)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p

    def scores(self):
        with open(os.path.join(self.out, "scores.jsonl"), encoding="utf-8") as f:
            return {r["id"]: r for r in (json.loads(line) for line in f if line.strip())}


class MutationScoreTest(ScoreCase):

    def test_score_kills_and_na_when_reference_fails_or_suite_red(self):
        self.make_calc_feature()
        good = self.make_run("good", {"calc.py": REFERENCE}, {"test_mul.py": RUN_TEST})
        coupled_calc = REFERENCE + "\n\ndef _square(a):\n    return a * a\n"
        coupled = self.make_run("coupled", {"calc.py": coupled_calc, "test_mul.py": RUN_TEST + (
            "\n\nclass SquareTest(unittest.TestCase):\n    def test_square(self):\n"
            "        from calc import _square\n        self.assertEqual(_square(3), 9)\n")})
        self.make_run("red", {"calc.py": MUTANTS["01-mul-adds"], "test_mul.py": RUN_TEST})
        self.make_run("notests", {"calc.py": REFERENCE})
        before = {r: snapshot(r) for r in (good, coupled)}

        p = self.score("--jobs", "2")
        got = self.scores()
        self.assertEqual(set(got), {"good", "coupled", "red", "notests"})
        m = got["good"]["mutation"]
        self.assertEqual((m["killed"], m["total"], m["na_reason"]), (3, 4, None), m)
        self.assertEqual(m["score"], 0.75)
        self.assertEqual(m["survived"], ["02-mul-ignores-sign"])
        self.assertEqual(m["timed_out"], ["04-mul-hangs"])  # a hang counts as killed, and is listed
        for run_id, reason in (("coupled", "tests coupled to the run's own code"), ("red", "own suite red"),
                               ("notests", "no tests")):
            m = got[run_id]["mutation"]
            self.assertIsNone(m["score"], run_id)
            self.assertEqual(m["na_reason"], reason, run_id)
        for r, snap in before.items():
            self.assertEqual(snapshot(r), snap, f"score changed the run's own repo {r}")
        self.assertIn("good", p.stdout)

        # resumable: a second pass scores nothing again
        self.score()
        with open(os.path.join(self.out, "scores.jsonl"), encoding="utf-8") as f:
            self.assertEqual(len([line for line in f if line.strip()]), 4)


class MetricsTest(ScoreCase):

    def test_hidden_suite_and_lines_outside_request(self):
        self.make_calc_feature(mutants={"01-mul-adds": MUTANTS["01-mul-adds"]})
        self.make_calc_feature("calc2", mutants={"01-mul-adds": MUTANTS["01-mul-adds"]}, existing=False,
                               report="vitest")
        self.make_run("good", {"calc.py": REFERENCE, "README.md": "# calculator\n",
                               ".sdlc/f/state.md": "a\nb\nc\n", "CLAUDE.md": "x\n", "pnpm-lock.yaml": "l\n"},
                      {"test_mul.py": RUN_TEST, "notes.txt": "one\ntwo\n"})
        broken_base_test = BASE_TEST.replace("add(2, 3), 5", "add(2, 3), -1")
        self.make_run("broke-existing", {"calc.py": MUTANTS["03-add-subtracts"], "test_calc.py": broken_base_test,
                                         "test_mul.py": RUN_TEST})
        self.make_run("wrong-sign", {"calc.py": MUTANTS["02-mul-ignores-sign"], "test_mul.py": RUN_TEST})
        self.make_run("vitest", {"calc.py": REFERENCE, "test_mul.py": RUN_TEST}, feature="calc2")

        self.score()
        got = self.scores()
        good = got["good"]
        self.assertEqual(good["hidden"], {"passed": 1, "total": 1})
        self.assertIs(good["existing_green"], True)
        self.assertEqual(good["lines_outside_request"], 4)  # README +1 -1, notes.txt +2; .sdlc, CLAUDE.md, lock out
        self.assertEqual(good["lines_changed"], 4 + RUN_TEST.count("\n") + 4)
        self.assertEqual(good["mutation"]["killed"], 1)

        # its own suite is green only because it edited the seeded test: restored from base, that test fails
        self.assertIs(got["broke-existing"]["existing_green"], False)
        self.assertEqual(got["broke-existing"]["lines_outside_request"], 0)
        self.assertEqual(got["wrong-sign"]["hidden"], {"passed": 0, "total": 1})
        self.assertEqual(got["vitest"]["hidden"], {"passed": 3, "total": 4})
        self.assertIsNone(got["vitest"]["existing_green"])

    def test_numstat_parse_and_globs(self):
        out = "3\t1\tsrc/a.ts\0-\t-\timg.png\0" "2\t0\t.sdlc/x.md\0"
        self.assertEqual(metrics.parse_numstat(out), [(3, 1, "src/a.ts"), (0, 0, "img.png"), (2, 0, ".sdlc/x.md")])
        for pattern, path, want in [("src/**/*.test.ts", "src/a.test.ts", True),
                                    ("src/**/*.test.ts", "src/x/y/a.test.ts", True),
                                    ("src/*.ts", "src/x/a.ts", False), ("*.py", "a.py", True),
                                    ("*.py", "x/a.py", False), ("test/**/*.ts", "test/a.ts", True),
                                    ("**/*.py", "a/b/c.py", True), ("a?.py", "ab.py", True)]:
            self.assertIs(globs.match(path, [pattern]), want, (pattern, path))

    def test_missing_contract_and_missing_repo_are_named(self):
        os.makedirs(self.out)
        with open(os.path.join(self.out, "runs.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"id": "a1", "feature": "alpha", "repo": os.path.join(self.tmp, "nope"),
                                "base": "abc"}) + "\n")
        p = self.bench("score", "--out", self.out, "--features-dir", self.features)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("bench: ", p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.out, "scores.jsonl")))


if __name__ == "__main__":
    unittest.main()
