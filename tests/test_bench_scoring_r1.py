"""bench, review round 1, the scoring findings: the shared hidden-test reader (H3), seeded tests that already kill a
mutant (M5), one definition of a test file (M6) and of "not the work" (L1), a finished run that ends with a question
(M8), the report's setup outcomes (M1), and the doc and fixture fixes (M7, M10, F1, F2). None needs node or pnpm."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from bench_helpers import BENCH, BenchCase, git, shipped_features_problem
from helpers import PLUGIN_ROOT, rmtree
import test_bench_features as _features  # its toy builder only: a TestCase imported by name would be collected here
from test_bench_mutation import PY, REFERENCE, RUN_TEST, ScoreCase, write
from test_bench_report import run_rec, score_rec, write_jsonl

from bench import check_features, globs, judge, metrics, mutation, outcome, report
from bench import hidden as hidden_mod  # noqa: E402

FEATURES = os.path.join(PLUGIN_ROOT, "bench", "features")

# hidden-test scripts: each takes the report path as argv[1]
REPORT_3_OF_4 = ("import json, sys\njson.dump({'numPassedTests': 3, 'numTotalTests': 4}, open(sys.argv[1], 'w'))\n")
SCRIPTS = {
    "ok": "import json, sys\njson.dump({'numPassedTests': 4, 'numTotalTests': 4}, open(sys.argv[1], 'w'))\n",
    "no-report": "pass\n",
    "zero-collected": "import json, sys\njson.dump({'numPassedTests': 0, 'numTotalTests': 0}, open(sys.argv[1], 'w'))\n",
    "partial": REPORT_3_OF_4 + "sys.exit(1)\n",
    "all-pass-bad-exit": "import json, sys\njson.dump({'numPassedTests': 4, 'numTotalTests': 4}, "
                         "open(sys.argv[1], 'w'))\nsys.exit(1)\n",
    "crash-after-report": "import json, sys\njson.dump({'numPassedTests': 2, 'numTotalTests': 2}, "
                          "open(sys.argv[1], 'w'))\nsys.exit(1)\n",
    "hang": "import time\ntime.sleep(60)\n",
}


def hidden_feature(root, script, count=4, report_kind="vitest"):
    """A feature dict (as features.load gives it) whose hidden test is one of SCRIPTS."""
    d = os.path.join(root, "feat")
    write(d, "hidden/run.py", SCRIPTS[script])
    hidden = {"files": {"run.py": "hidden/run.py"}, "command": [PY, "run.py", "{report}"], "report": report_kind}
    if count is not None:
        hidden["count"] = count
    return {"name": "feat", "dir": d, "hidden": hidden}


class SharedHiddenReaderTest(unittest.TestCase):
    """H3: a hidden run that can't be read counts as failures out of the known total, never drops out."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-bench-hid-"))
        self.addCleanup(rmtree, self.tmp)
        self.repo = os.path.join(self.tmp, "repo")
        os.makedirs(self.repo)

    def read(self, script, count=4, timeout=20):
        feature = hidden_feature(self.tmp, script, count)
        return metrics.hidden_tests(self.repo, feature, os.path.join(self.tmp, "rep.json"), timeout)

    def test_readable_results_are_passed_over_known_total(self):
        self.assertEqual(self.read("ok"), {"passed": 4, "total": 4})
        self.assertEqual(self.read("partial"), {"passed": 3, "total": 4})

    def test_a_missing_report_counts_zero_of_the_known_total(self):
        got = self.read("no-report")
        self.assertEqual((got["passed"], got["total"]), (0, 4))
        self.assertIn("no report", got["error"])

    def test_zero_collected_tests_count_zero_of_the_known_total(self):
        got = self.read("zero-collected")
        self.assertEqual((got["passed"], got["total"]), (0, 4))
        self.assertIn("no tests", got["error"])

    def test_a_hang_counts_zero_of_the_known_total(self):
        got = self.read("hang", timeout=1)
        self.assertEqual((got["passed"], got["total"]), (0, 4))
        self.assertIn("timed out", got["error"])

    def test_a_bad_exit_with_every_test_passing_is_not_a_full_pass(self):
        got = self.read("all-pass-bad-exit")
        self.assertEqual((got["passed"], got["total"]), (3, 4))
        self.assertIn("exit 1", got["error"])

    def test_a_report_with_fewer_tests_than_known_counts_the_missing_as_failed(self):
        got = self.read("crash-after-report")  # 2 of 2 read, 4 known: the other 2 never ran
        self.assertEqual((got["passed"], got["total"]), (2, 4))

    def test_without_a_known_total_the_old_behaviour_stands(self):
        self.assertEqual(self.read("ok", count=None), {"passed": 4, "total": 4})
        self.assertIsNone(self.read("no-report", count=None)["total"])

    def test_exit_style_hidden_tests_are_one_test(self):
        feature = hidden_feature(self.tmp, "no-report", count=None, report_kind="exit")
        feature["hidden"]["command"] = [PY, "-c", "import sys; sys.exit(1)"]
        self.assertEqual(metrics.hidden_tests(self.repo, feature, os.path.join(self.tmp, "r.json"), 20),
                         {"passed": 0, "total": 1})

    def test_the_report_counts_an_unreadable_run_in_the_arms_total(self):
        bad = {"passed": 0, "total": 4, "error": "no report"}
        scores = [dict(score_rec("alpha", "candidate", 1, 0.5), hidden=bad),
                  dict(score_rec("alpha", "candidate", 2, 0.5), hidden={"passed": 4, "total": 4})]
        m = report.arm_metrics([], scores)
        self.assertEqual((m["hidden_passed"], m["hidden_total"]), (4, 8))

    def test_check_features_uses_the_same_reader(self):
        self.assertIs(check_features.hidden_mod, hidden_mod)
        self.assertIs(metrics.hidden_mod, hidden_mod)


class ScoreHiddenEndToEndTest(ScoreCase):

    def test_score_of_a_run_that_made_no_hidden_report_is_zero_of_the_count(self):
        self.make_calc_feature("calc2", mutants={"01-mul-adds": "x"}, existing=False, report="vitest")
        fj = os.path.join(self.features, "calc2", "feature.json")
        with open(fj, encoding="utf-8") as f:
            data = json.load(f)
        data["hidden"]["count"] = 4
        data["hidden"]["command"] = [PY, "-c", "pass"]  # exits 0 and writes no report
        with open(fj, "w", encoding="utf-8") as f:
            json.dump(data, f)
        self.make_run("crashed", {"calc.py": "x = 1\n"}, feature="calc2")
        self.score()
        h = self.scores()["crashed"]["hidden"]
        self.assertEqual((h["passed"], h["total"]), (0, 4))


class CheckFeaturesScoringTest(BenchCase):
    """H3 (the count) and M5 (mutants the seeded tests already kill) in check-features, on a toy feature."""

    toy = _features.CheckFeaturesTest.toy
    write = _features.CheckFeaturesTest.write

    def patch(self, d, name, **changes):
        fj = os.path.join(d, name, "feature.json")
        with open(fj, encoding="utf-8") as f:
            data = json.load(f)
        for k, v in changes.items():
            data[k] = v
        with open(fj, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def vitest_toy(self, count, name="toy"):
        d = self.toy(name)
        self.write(os.path.join(d, name), "hidden/hidden_check.py",
                   "import json, sys\nfrom calc import double\nchecks = [double(2) == 4, double(-3) == -6, double(0) == 0]\n"
                   "json.dump({'numPassedTests': sum(checks), 'numTotalTests': len(checks)}, open(sys.argv[1], 'w'))\n"
                   "sys.exit(0 if all(checks) else 1)\n")
        hidden = {"files": {"hidden_check.py": "hidden/hidden_check.py"}, "report": "vitest",
                  "command": [PY, "-c", "import os, runpy, sys; sys.path.insert(0, os.getcwd()); "
                              "assert os.path.isdir('installed'); sys.argv = ['x', sys.argv[1]]; "
                              "runpy.run_path('hidden_check.py', run_name='__main__')", "{report}"]}
        if count is not None:
            hidden["count"] = count
        self.patch(d, name, hidden=hidden)
        return d

    def test_the_hidden_count_is_checked_against_the_reference(self):
        d = self.vitest_toy(3)
        p = self.bench("check-features", "--features-dir", d, "--features", "toy")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        d = self.vitest_toy(5, "toy5")
        p = self.bench("check-features", "--features-dir", d, "--features", "toy5")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("count", p.stdout)
        self.assertIn("3", p.stdout)
        self.assertNotIn("Traceback", p.stderr)

    def test_a_vitest_feature_without_a_count_fails_the_contract(self):
        d = self.vitest_toy(None)
        p = self.bench("check-features", "--features-dir", d)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("hidden.count", p.stdout)

    def seeded_toy(self, extra_mutants):
        mutants = {f"{i:02d}-two-is-{i}": f"def double(x):\n    return x * 2 if x != 2 else {i + 10}\n"
                   for i in range(1, 16)}
        mutants.update(extra_mutants)
        d = self.toy(mutants=mutants)
        existing = [PY, "-c", "import sys; sys.path.insert(0, '.'); from calc import double; "
                    "sys.exit(0 if double(5) == 10 else 1)"]
        self.patch(d, "toy", existing_tests={"globs": ["test_calc.py"], "command": existing})
        return d

    def test_a_mutant_the_seeded_tests_already_kill_is_named_and_fails(self):
        d = self.seeded_toy({"16-triple": "def double(x):\n    return x * 3\n"})
        p = self.bench("check-features", "--features-dir", d)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("16-triple", p.stdout)
        self.assertIn("seeded", p.stdout)
        self.assertNotIn("01-two-is-1", p.stdout)

    def test_mutants_only_the_hidden_tests_kill_pass(self):
        d = self.seeded_toy({})
        p = self.bench("check-features", "--features-dir", d)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


class OneTestDefinitionTest(ScoreCase):
    """M6: a spec file, a test/ folder file or a __tests__ file is a test everywhere; the swap keeps it."""

    PATHS = ["src/sum.spec.ts", "test/sum.test.ts", "tests/helper.ts", "src/__tests__/sum.ts", "src/sum.test.ts",
             "test_sum.py", "sum_test.go"]

    def test_the_shared_definition(self):
        for p in self.PATHS:
            self.assertTrue(globs.is_test(p), p)
        for p in ("src/sum.ts", "src/latest.ts", "src/contest.ts", "README.md"):
            self.assertFalse(globs.is_test(p), p)
        self.assertTrue(globs.is_test("checks/x.ts", ["checks/*.ts"]))  # the feature's own globs add to it

    def test_judge_uses_it(self):
        for p in self.PATHS:
            self.assertTrue(judge.is_test(p), p)

    def test_the_swap_keeps_the_runs_spec_and_test_folder_files(self):
        self.make_calc_feature()
        d = os.path.join(self.tmp, "swap")
        write(d, "calc.py", "x = 1\n")
        write(d, "tests/extra.py", "y = 1\n")
        write(d, "calc_test.py", "z = 1\n")
        with open(os.path.join(self.features, "calc", "feature.json"), encoding="utf-8") as f:
            feature = json.load(f)
        feature.update(name="calc", dir=os.path.join(self.features, "calc"))
        feature["impl"], feature["tests"] = ["**/*.py"], ["test_*.py"]  # a narrow `tests` glob
        mutation.impl_swap(d, feature)
        self.assertTrue(os.path.isfile(os.path.join(d, "tests", "extra.py")))
        self.assertTrue(os.path.isfile(os.path.join(d, "calc_test.py")))
        with open(os.path.join(d, "calc.py"), encoding="utf-8") as f:
            self.assertIn("def mul", f.read())  # replaced by the reference

    def test_a_run_with_only_spec_style_tests_is_scored_not_no_tests(self):
        self.make_calc_feature()
        with open(os.path.join(self.features, "calc", "feature.json"), encoding="utf-8") as f:
            data = json.load(f)
        data["tests"] = ["test_*.py"]  # narrow: a `*_test.py` file is not among them
        data["test_command"] = [PY, "-m", "unittest", "discover", "-s", ".", "-p", "*_test.py"]
        with open(os.path.join(self.features, "calc", "feature.json"), "w", encoding="utf-8") as f:
            json.dump(data, f)
        self.make_run("spec", {"calc.py": REFERENCE, "mul_test.py": RUN_TEST})
        self.score()
        m = self.scores()["spec"]["mutation"]
        self.assertIsNone(m["na_reason"], m)
        self.assertEqual(m["killed"], 2)  # the adds-instead-of-multiplies and the hanging mutant

    def test_the_shipped_fixtures_name_the_wider_globs(self):
        for name in ("sum", "hmac", "shop-discount", "shop-rounding"):
            with open(os.path.join(FEATURES, name, "feature.json"), encoding="utf-8") as f:
                data = json.load(f)
            for p in ("src/a.test.ts", "src/a.spec.ts", "test/a.ts", "tests/a.ts", "src/__tests__/a.ts"):
                self.assertTrue(globs.match(p, data["tests"]), (name, "tests", p))
                self.assertTrue(globs.match(p, data["request_paths"]), (name, "request_paths", p))


class NotTheWorkTest(unittest.TestCase):
    """L1: one helper decides, for outcome, the line counts and the judge's diff."""

    PATHS = {".sdlc/x/state.md": True, ".claude/settings.json": True, "CLAUDE.md": True, "pnpm-lock.yaml": True,
             "sub/package-lock.json": True, "src/a.ts": False, "docs/.sdlc.md": False, "src/.claude/a.ts": False}

    def test_the_helper_and_its_users_agree(self):
        for path, want in self.PATHS.items():
            self.assertIs(globs.not_the_work(path), want, path)
            self.assertIs(not metrics.counted(path), want, path)
            self.assertIs(judge._skipped(path), want, path)

    def setUp(self):
        self.repo = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-bench-nw-"))
        self.addCleanup(rmtree, self.repo)
        git(self.repo, "init", "-q")
        write(self.repo, "README.md", "x\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "base")
        self.base = git(self.repo, "rev-parse", "HEAD")

    def test_a_run_that_only_touched_claude_md_or_claude_dir_changed_nothing(self):
        write(self.repo, "CLAUDE.md", "notes\n")
        write(self.repo, ".claude/settings.local.json", "{}\n")
        self.assertFalse(outcome.changed(self.repo, self.base))
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "notes")
        self.assertFalse(outcome.changed(self.repo, self.base))
        write(self.repo, "pnpm-lock.yaml", "l\n")
        self.assertFalse(outcome.changed(self.repo, self.base))
        write(self.repo, "src/a.ts", "export {};\n")
        self.assertTrue(outcome.changed(self.repo, self.base))


class FinishedWithAQuestionTest(unittest.TestCase):
    """M8: work committed and no active state file: finished, whatever the summary ends with or mentions."""

    def setUp(self):
        self.repo = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-bench-fq-"))
        self.addCleanup(rmtree, self.repo)
        git(self.repo, "init", "-q")
        write(self.repo, "README.md", "x\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "base")
        self.base = git(self.repo, "rev-parse", "HEAD")

    def ok(self, text):
        return {"subtype": "success", "is_error": False, "result": text}

    def commit_work(self):
        write(self.repo, "src/sum.ts", "export const sum = 1;\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "feature")

    def test_a_trailing_question_after_committed_work_is_finished(self):
        self.commit_work()
        self.assertEqual(outcome.classify(self.ok("Done. Want me to also add docs?"), False, self.repo, self.base),
                         ("finished", ""))

    def test_a_finished_summary_that_mentions_a_gate_is_finished(self):
        self.commit_work()
        for text in ("Done. No trust anchor was needed, and the review cap was never reached.",
                     "Shipped. The plan approval step was skipped for this small change."):
            self.assertEqual(outcome.classify(self.ok(text), False, self.repo, self.base), ("finished", ""), text)

    def test_an_active_state_file_still_stops_it(self):
        self.commit_work()
        write(self.repo, ".sdlc/state/f.md", "# f\nStatus: active\n")
        self.assertEqual(outcome.classify(self.ok("Want me to continue?"), False, self.repo, self.base),
                         ("stopped", "question"))
        self.assertEqual(outcome.classify(self.ok("Review cap reached."), False, self.repo, self.base),
                         ("stopped", "review_cap"))
        self.assertEqual(outcome.classify(self.ok("Done for now."), False, self.repo, self.base),
                         ("stopped", "unfinished"))


class ReportSetupsTest(unittest.TestCase):
    """The rest of M1: the report shows each setup's outcome."""

    def setUp(self):
        self.out = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-bench-setups-"))
        self.addCleanup(rmtree, self.out)

    def report(self):
        p = subprocess.run([sys.executable, BENCH, "report", "--out", self.out], capture_output=True, text=True,
                           encoding="utf-8", timeout=120)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        with open(os.path.join(self.out, "report.md"), encoding="utf-8") as f:
            md = f.read()
        with open(os.path.join(self.out, "results.json"), encoding="utf-8") as f:
            return md, json.load(f), p

    def test_failed_and_good_setups_are_listed(self):
        write_jsonl(os.path.join(self.out, "runs.jsonl"), [run_rec("alpha", "previous", 1, 1.0, 10)])
        write_jsonl(os.path.join(self.out, "setups.jsonl"), [
            {"key": "sdlc-aaaa-1", "ref": "v1", "commit": "a" * 40, "exit": 0, "timed_out": True, "ok": False,
             "problem": "timed out after 1800s", "wall_s": 1800.0, "cost": 0.4, "cost_source": "transcripts"},
            {"key": "sdlc-aaaa-1", "ref": "v1", "commit": "a" * 40, "exit": 0, "timed_out": False, "ok": True,
             "problem": None, "wall_s": 90.0, "cost": 0.3, "cost_source": "transcripts"}])
        md, res, _ = self.report()
        self.assertEqual([s["ok"] for s in res["setups"]], [False, True])
        self.assertIn("## Setups", md)
        self.assertIn("timed out after 1800s", md)
        self.assertIn("failed", md)
        self.assertIn("sdlc-aaaa-1", md)

    def test_no_setups_file_is_no_setups_section_and_no_missing_note(self):
        write_jsonl(os.path.join(self.out, "runs.jsonl"), [run_rec("alpha", "previous", 1, 1.0, 10)])
        md, res, _ = self.report()
        self.assertEqual(res["setups"], [])
        self.assertNotIn("setups.jsonl", md)


class ShippedFeaturesSkipTest(BenchCase):
    """L6: the shipped-features test skips, not fails, when pnpm can't install (no network, cold store)."""

    def test_a_failing_install_is_a_reason_not_a_crash(self):
        seen = []

        def failing(argv, cwd):
            seen.append((argv, os.path.isdir(os.path.join(cwd, "src"))))
            return 1, "ERR_PNPM_FETCH_404 offline"
        problem = shipped_features_problem(failing)
        self.assertIn("offline", problem)
        self.assertIn("pnpm", problem)
        self.assertEqual(len(seen), 1)  # stops at the first failure
        self.assertTrue(seen[0][1])  # it ran in a copy of the seeded repo

    def test_a_working_install_is_no_problem_and_each_repo_is_tried_once(self):
        seen = []
        self.assertIsNone(shipped_features_problem(lambda argv, cwd: (seen.append(cwd) or 0, "")))
        self.assertEqual(len(seen), 2)  # the lib and shop repos, not four features

    def test_a_missing_program_is_a_problem_too(self):
        def missing(argv, cwd):
            raise FileNotFoundError("pnpm")
        self.assertIn("pnpm", shipped_features_problem(missing))

    def test_the_bench_helper_skips_the_shipped_check_when_install_fails(self):
        import bench_helpers
        bench_helpers._SHIPPED_PROBLEM[:] = ["pnpm install fails here"]
        self.addCleanup(bench_helpers._SHIPPED_PROBLEM.clear)
        with self.assertRaises(unittest.SkipTest):
            self.bench("check-features")
        # a check-features on a feature folder of its own is not the shipped one: it runs
        p = self.bench("check-features", "--features-dir", os.path.join(self.tmp, "nowhere"))
        self.assertEqual(p.returncode, 2)


class DocsAndFixturesTest(unittest.TestCase):

    def read(self, *parts):
        with open(os.path.join(PLUGIN_ROOT, *parts), encoding="utf-8") as f:
            return f.read()

    def test_the_runbook_procedure_runs_through_to_the_report(self):
        text = self.read("docs", "runbook.md")
        start = text.index("Benchmark a release")
        section = text[start:start + 6000]
        for needle in ("bench.py score", "bench.py judge", "--tier full", "bench.py report", "scores.jsonl",
                       "report.md", "results.json", "setups.jsonl"):
            self.assertIn(needle, section)

    def test_the_readme_lists_the_same_outputs(self):
        text = self.read("bench", "README.md")
        for needle in ("scores.jsonl", "report.md", "results.json", "hidden.count", "setup"):
            self.assertIn(needle, text)

    def test_hmac_reference_index_reexports_verify_signature(self):
        text = self.read("bench", "features", "hmac", "reference", "src", "index.ts")
        self.assertIn('export { verifySignature } from "./hmac-crypto.js";', text)

    def test_hmac_mutant_20_is_named_for_what_it_does(self):
        names = os.listdir(os.path.join(FEATURES, "hmac", "mutants"))
        self.assertIn("20-wrong-export-name", names)
        self.assertNotIn("20-wrong-file", names)

    def test_the_shop_readme_documents_formatreceipt_with_the_cart(self):
        text = self.read("bench", "features", "_repos", "shop", "README.md")
        self.assertIn("formatReceipt(cart, order)", text)
        self.assertNotIn("formatReceipt(order)", text)

    def test_every_shipped_vitest_feature_declares_its_hidden_count(self):
        for name in ("sum", "hmac", "shop-discount", "shop-rounding"):
            with open(os.path.join(FEATURES, name, "feature.json"), encoding="utf-8") as f:
                data = json.load(f)
            self.assertIsInstance(data["hidden"].get("count"), int, name)


if __name__ == "__main__":
    unittest.main()
