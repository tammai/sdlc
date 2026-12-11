"""bench.py check-features: the shipped features and the checks themselves (BENCH-07 AC-011).

The shipped features need node and pnpm (and the network on a cold pnpm store); the checks' own tests use a toy
Python feature whose hidden test is a script judged by its exit code, so they need neither.
"""
import json
import os
import shutil
import subprocess
import sys
import unittest

from bench_helpers import BenchCase, git
from helpers import PLUGIN_ROOT

SHIPPED = os.path.join(PLUGIN_ROOT, "bench", "features")

CALC = "def double(x):\n    return x * 2\n"
HIDDEN = ("import sys\nfrom calc import double\n"
          "sys.exit(0 if double(2) == 4 and double(-3) == -6 and double(0) == 0 else 1)\n")


class CheckFeaturesTest(BenchCase):

    def toy(self, name="toy", mutants=None, request="Add double(x).", install=True):
        """A feature whose impl is calc.py, its hidden test a script, its install a marker folder."""
        d = os.path.join(self.tmp, "toyfeatures", name)
        repo = os.path.join(d, "repo")
        os.makedirs(repo)
        with open(os.path.join(repo, "calc.py"), "w", encoding="utf-8") as f:
            f.write("def double(x):\n    raise NotImplementedError\n")
        with open(os.path.join(repo, ".gitignore"), "w", encoding="utf-8") as f:
            f.write("installed/\n")
        self.write(d, "reference/calc.py", CALC)
        self.write(d, "hidden/hidden_check.py", HIDDEN)
        if mutants is None:
            mutants = {f"{i:02d}-plus-{i}": f"def double(x):\n    return x * 2 + {i}\n" for i in range(1, 16)}
        for m, body in mutants.items():
            self.write(d, f"mutants/{m}/calc.py", body)
            self.write(d, f"mutants/{m}/WHY.md", f"{m}\n")
        py = sys.executable
        data = {
            "request": request, "repo": "repo", "estimate_usd": {"vanilla": 0.1, "sdlc": 0.5},
            "impl": ["**/*.py"], "tests": ["**/test_*.py", "hidden_check.py"],
            "test_command": [py, "-c", "pass"], "reference": "reference", "mutants": "mutants",
            "hidden": {"files": {"hidden_check.py": "hidden/hidden_check.py"},
                       "command": [py, "-c", "import os, runpy, sys; sys.path.insert(0, os.getcwd()); "
                                   "assert os.path.isdir('installed'), 'not installed'; "
                                   "runpy.run_path('hidden_check.py', run_name='__main__')"],
                       "report": "exit"},
            "request_paths": ["calc.py"],
        }
        if install:
            data["install"] = [py, "-c", "import os; os.makedirs('installed', exist_ok=True)"]
        self.write(d, "feature.json", json.dumps(data))
        return os.path.dirname(d)

    def write(self, base, rel, text):
        path = os.path.join(base, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def check(self, features_dir, *extra):
        return self.bench("check-features", "--features-dir", features_dir, *extra)

    def test_good_toy_feature_passes(self):
        d = self.toy()
        p = self.check(d)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("toy", p.stdout)
        self.assertIn("15/15", p.stdout)
        # the feature's own folder was never written to
        self.assertFalse(os.path.exists(os.path.join(d, "toy", "repo", "installed")))
        self.assertFalse(os.path.exists(os.path.join(d, "toy", "repo", "hidden_check.py")))

    def test_names_a_surviving_mutant_and_fails(self):
        mutants = {f"{i:02d}-plus-{i}": f"def double(x):\n    return x * 2 + {i}\n" for i in range(1, 16)}
        mutants["16-same-as-reference"] = "def double(x):\n    return x + x\n"
        d = self.toy(mutants=mutants)
        p = self.check(d)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("16-same-as-reference", p.stdout)
        self.assertNotIn("01-plus-1", p.stdout)

    def test_too_few_mutants_or_empty_request_fail(self):
        d = self.toy(mutants={"01-plus-1": "def double(x):\n    return x * 2 + 1\n"})
        p = self.check(d)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("15", p.stdout)
        with open(os.path.join(d, "toy", "feature.json"), encoding="utf-8") as f:
            data = json.load(f)
        data["request"] = "   "
        with open(os.path.join(d, "toy", "feature.json"), "w", encoding="utf-8") as f:
            json.dump(data, f)
        p = self.check(d)
        self.assertNotEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("request", p.stdout + p.stderr)

    def test_reference_failing_hidden_tests_fails(self):
        d = self.toy()
        self.write(os.path.join(d, "toy"), "reference/calc.py", "def double(x):\n    return x * 3\n")
        p = self.check(d)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("reference", p.stdout)

    def test_missing_install_is_a_failure_not_a_traceback(self):
        d = self.toy(install=False)
        p = self.check(d)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertNotIn("Traceback", p.stderr)

    def test_only_named_features_and_shared_repo_folder(self):
        d = self.toy("first")
        self.toy("second")
        os.makedirs(os.path.join(d, "_repos", "shared"))  # no feature.json: not a feature
        p = self.check(d, "--features", "second")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("second", p.stdout)
        self.assertNotIn("first", p.stdout)
        p = self.check(d, "--features", "nope")
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertTrue(p.stderr.startswith("bench: "), p.stderr)

    def test_globs(self):
        from bench.globs import match

        def glob_match(pattern, path):
            return match(path, [pattern])
        self.assertTrue(glob_match("src/**/*.ts", "src/a.ts"))
        self.assertTrue(glob_match("src/**/*.ts", "src/x/y/a.ts"))
        self.assertFalse(glob_match("src/*.ts", "src/x/a.ts"))
        self.assertTrue(glob_match("src/*.ts", "src/a.ts"))
        self.assertFalse(glob_match("src/**/*.ts", "lib/a.ts"))
        self.assertTrue(glob_match("**/test_*.py", "test_a.py"))
        self.assertFalse(glob_match("src/*.ts", "src/a.tsx"))


class RunnerInstallTest(BenchCase):

    def test_base_runs_the_feature_install_before_setup(self):
        d = os.path.join(self.features, "alpha")
        with open(os.path.join(d, "repo", ".gitignore"), "w", encoding="utf-8") as f:
            f.write("node_modules/\n")
        with open(os.path.join(d, "feature.json"), encoding="utf-8") as f:
            data = json.load(f)
        data["install"] = [sys.executable, "-c",
                           "import os; os.makedirs('node_modules', exist_ok=True); "
                           "open('node_modules/ok', 'w').write('1')"]
        with open(os.path.join(d, "feature.json"), "w", encoding="utf-8") as f:
            json.dump(data, f)
        p = self.bench("run", *self.common(), "--out", self.out, "--claude", self.fake, "--yes", "--runs", "1",
                       "--features", "alpha", "--jobs", "1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        recs = self.records()
        self.assertEqual(len(recs), 3)
        for rec in recs:
            self.assertTrue(os.path.isfile(os.path.join(rec["repo"], "node_modules", "ok")), rec["arm"])
            self.assertEqual(git(rec["repo"], "ls-files", "node_modules"), "")
        # the source folder stays clean
        self.assertFalse(os.path.exists(os.path.join(d, "repo", "node_modules")))

    def test_failing_install_stops_with_a_message(self):
        d = os.path.join(self.features, "alpha")
        with open(os.path.join(d, "feature.json"), encoding="utf-8") as f:
            data = json.load(f)
        data["install"] = [sys.executable, "-c", "import sys; sys.exit(3)"]
        with open(os.path.join(d, "feature.json"), "w", encoding="utf-8") as f:
            json.dump(data, f)
        p = self.bench("run", *self.common(), "--out", self.out, "--claude", self.fake, "--yes", "--runs", "1",
                       "--features", "alpha", "--jobs", "1")
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("bench: ", p.stderr)
        self.assertIn("install", p.stderr)
        self.assertNotIn("Traceback", p.stderr)


@unittest.skipUnless(shutil.which("node") and shutil.which("pnpm"),
                     "needs node and pnpm (and the network on a cold pnpm store)")
class ShippedFeaturesTest(BenchCase):

    def test_shipped_features_pass_check_features(self):
        p = self.bench("check-features", timeout=1200)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        for name in ("sum", "hmac", "shop-discount", "shop-rounding"):
            self.assertIn(name, p.stdout)
        names = sorted(n for n in os.listdir(SHIPPED) if os.path.isfile(os.path.join(SHIPPED, n, "feature.json")))
        self.assertEqual(names, ["hmac", "shop-discount", "shop-rounding", "sum"])


if __name__ == "__main__":
    unittest.main()
