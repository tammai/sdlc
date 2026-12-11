"""bench.py run: the --yes stop, one claude call per run, resume and the spend cap (BENCH-07 AC-002, AC-003)."""
import json
import os
import unittest

from bench_helpers import BenchCase


class BenchRunnerTest(BenchCase):

    def run_bench(self, *extra, mode="ok"):
        return self.bench("run", *self.common(), "--out", self.out, "--claude", self.fake, "--tier", "release",
                          "--seed", "1", *extra, mode=mode)

    def test_run_needs_yes_and_calls_claude_per_arm(self):
        p = self.run_bench()
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("--yes", p.stdout + p.stderr)
        self.assertIn("estimate", (p.stdout + p.stderr).lower())
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.records(), [])

        p = self.run_bench("--yes", "--runs", "1", "--features", "alpha")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        calls = self.calls()
        setups = [c for c in calls if c["argv"][c["argv"].index("-p") + 1].startswith("/sdlc:setup")]
        work = [c for c in calls if c not in setups]
        self.assertEqual(len(setups), 2)  # one per plugin version, cached after
        self.assertEqual(len(work), 3)
        by_arm = {}
        for rec in self.records():
            by_arm[rec["arm"]] = rec
        self.assertEqual(set(by_arm), {"previous", "candidate", "vanilla"})
        for c in work:
            argv = c["argv"]
            self.assertIn("--output-format", argv)
            run_dir = os.path.dirname(c["cwd"])
            rec = next(r for r in self.records() if os.path.realpath(r["repo"]) == os.path.realpath(c["cwd"]))
            if rec["arm"] == "vanilla":
                self.assertNotIn("--plugin-dir", argv)
                self.assertEqual(argv[argv.index("-p") + 1], "Add alpha.")
            else:
                plugin = argv[argv.index("--plugin-dir") + 1]
                with open(os.path.join(plugin, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
                    self.assertEqual(json.load(f)["version"], "v1" if rec["arm"] == "previous" else "v2")
                self.assertTrue(argv[argv.index("-p") + 1].startswith("/sdlc:start "))
            self.assertTrue(os.path.isfile(os.path.join(run_dir, "result.json")))
        # each run had its own copy of the repo
        self.assertEqual(len({c["cwd"] for c in work}), 3)
        for rec in self.records():
            self.assertEqual(rec["outcome"], "finished")
            self.assertEqual(rec["cost_source"], "transcripts")

    def test_rerun_resumes_and_max_cost_stops_new_runs(self):
        p = self.run_bench("--yes", "--runs", "1", "--features", "alpha", "--jobs", "1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        first = len(self.calls())
        p = self.run_bench("--yes", "--runs", "1", "--features", "alpha", "--jobs", "1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(len(self.calls()), first)  # nothing ran again
        self.assertEqual(len(self.records()), 3)
        # a second round under a cap already passed: no new run starts
        p = self.run_bench("--yes", "--runs", "2", "--features", "alpha", "--jobs", "1", "--max-cost", "0.001")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(len(self.calls()), first)
        self.assertIn("max-cost", p.stdout + p.stderr)
        # a half-made run folder from an interrupted batch is redone from a fresh copy
        junk = os.path.join(self.out, "runs", "alpha.previous.r2", "repo", "junk.txt")
        os.makedirs(os.path.dirname(junk))
        with open(junk, "w", encoding="utf-8") as f:
            f.write("left by a killed run\n")
        p = self.run_bench("--yes", "--runs", "2", "--features", "alpha", "--jobs", "1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(len(self.records()), 6)
        self.assertEqual(len(self.calls()), first + 3)
        self.assertFalse(os.path.exists(junk))
        self.assertIn("alpha.previous.r2", {r["id"] for r in self.records()})

    def test_a_hung_run_is_killed_and_recorded_as_a_timeout(self):
        p = self.run_bench("--yes", "--runs", "1", "--features", "alpha", "--timeout", "3", "--jobs", "3",
                           mode="hang")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        recs = self.records()
        self.assertEqual(len(recs), 3)
        for rec in recs:
            self.assertEqual((rec["outcome"], rec["outcome_detail"]), ("failed", "timeout"))
            self.assertTrue(rec["timed_out"])

    def test_a_missing_ref_is_named_without_a_traceback(self):
        p = self.bench("run", "--previous", "nope", "--candidate", "v2", "--features-dir", self.features,
                       "--plugin-repo", self.plugin_repo, "--out", self.out, "--claude", self.fake, "--yes",
                       "--runs", "1", "--features", "alpha")
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("nope", p.stderr)
        self.assertNotIn("Traceback", p.stderr)


if __name__ == "__main__":
    unittest.main()
