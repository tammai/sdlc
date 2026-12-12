"""bench.py run, review round 1: cost per attempt (H1), Ctrl-C (H2), failed setups (M1), refs as commits (M2),
the spend cap with missing costs (M4) and the user's own sdlc plugin (M9)."""
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import unittest

from bench_helpers import BenchCase, git

from bench import procs, runner, transcripts


def jsonl(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def read_line(path):
    with open(path, encoding="utf-8") as f:
        return f.readline()


def alive(pid):
    """A process that still runs (a zombie waiting to be reaped is gone)."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    stat = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(stat) and not stat.startswith("Z")


class RunnerR1Case(BenchCase):
    def run_bench(self, *extra, mode="ok", **env):
        return self.bench("run", *self.common(), "--out", self.out, "--claude", self.fake, "--tier", "release",
                          "--seed", "1", *extra, mode=mode, **env)

    def one_round(self, *extra, **kw):
        return self.run_bench("--yes", "--runs", "1", "--features", "alpha", "--jobs", "1", *extra, **kw)


class CostPerAttemptTest(RunnerR1Case):
    """H1: a run redone in the same folder pays for its own transcripts only."""

    def test_a_rerun_into_a_deleted_run_area_does_not_add_the_earlier_sessions_cost(self):
        p = self.one_round()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        first = {r["id"]: r["cost"] for r in self.records()}
        self.assertEqual(len(first), 3)
        self.assertTrue(all(c > 0 for c in first.values()))
        # the maintainer deletes the records and the run folders but keeps the config dir's old transcripts
        os.remove(os.path.join(self.out, "runs.jsonl"))
        shutil.rmtree(os.path.join(self.out, "runs"))
        p = self.one_round()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        again = {r["id"]: r["cost"] for r in self.records()}
        self.assertEqual(again.keys(), first.keys())
        for rid, cost in again.items():
            self.assertAlmostEqual(cost, first[rid], places=9, msg=rid)

    def test_run_cost_counts_only_rows_since_the_attempt_started(self):
        root = os.path.join(self.tmp, "projects")
        repo = os.path.join(self.tmp, "repo")
        os.makedirs(repo)
        folder = transcripts.project_dir(root, repo)
        os.makedirs(folder)

        def row(i, ts):
            return json.dumps({"type": "assistant", "timestamp": ts, "message": {
                "id": f"m{i}", "model": "claude-sonnet-5-5",
                "usage": {"input_tokens": 1000, "output_tokens": 0}}}) + "\n"
        with open(os.path.join(folder, "old.jsonl"), "w", encoding="utf-8") as f:
            f.write(row(1, "2026-12-11T10:00:00.000Z") + row(2, "2026-12-11T10:00:05Z"))
        with open(os.path.join(folder, "new.jsonl"), "w", encoding="utf-8") as f:
            f.write(row(3, "2026-12-11T11:00:00.500Z") + "not json\n")
        prices = transcripts.load_prices()
        everything = transcripts.run_cost(root, repo, None, None, prices)
        self.assertEqual(everything["api_calls"], 3)
        since = 1796986800.0  # 2026-12-11T11:00:00Z
        cost = transcripts.run_cost(root, repo, None, None, prices, since=since)
        self.assertEqual(cost["api_calls"], 1)
        self.assertEqual(cost["segments"], 1)
        self.assertAlmostEqual(cost["cost"], everything["cost"] / 3)


class InterruptTest(RunnerR1Case):
    """H2: Ctrl-C stops the batch: nothing new starts, the running claude and its children are killed, no record."""

    @unittest.skipUnless(os.name == "posix", "SIGINT and process groups are POSIX")
    def test_sigint_starts_no_further_run_and_kills_the_process_group(self):
        fifo = os.path.join(self.tmp, "ready")
        os.mkfifo(fifo)
        proc = self.bench_popen("run", *self.common(), "--out", self.out, "--claude", self.fake, "--tier", "release",
                                "--seed", "1", "--yes", "--runs", "2", "--features", "alpha", "--jobs", "1",
                                mode="hang-runs", FAKE_READY=fifo)
        self.addCleanup(lambda: proc.poll() is None and proc.kill())
        box = []
        reader = threading.Thread(target=lambda: box.append(read_line(fifo)), daemon=True)
        reader.start()
        reader.join(60)
        self.assertTrue(box, "the first run never started")
        child, grandchild = (int(x) for x in box[0].split())
        self.assertTrue(alive(child) and alive(grandchild))
        proc.send_signal(signal.SIGINT)
        out, err = proc.communicate(timeout=60)
        self.assertEqual(proc.returncode, 130, out + err)
        self.assertIn("bench: ", err)
        self.assertNotIn("Traceback", err)
        self.assertFalse(alive(child), "the claude run outlived bench.py")
        self.assertFalse(alive(grandchild), "a child of the claude run outlived bench.py")
        calls = self.calls()
        work = [c for c in calls if not c["prompt"].startswith("/sdlc:setup")]
        self.assertEqual(len(work), 1, "a queued run started after Ctrl-C")
        self.assertEqual(self.records(), [])  # the killed run left no line: a rerun redoes it

    def test_pool_drops_queued_items_and_kills_running_children_on_interrupt(self):
        started, killed = [], []
        running = threading.Barrier(3)  # the two workers holding a child, and this test

        def work(item):
            started.append(item)
            if item == 0:
                return "first"
            proc = procs.popen([sys.executable, "-c", "import time; time.sleep(60)"])
            killed.append(proc)
            running.wait(30)
            procs.wait(proc, 60)

        procs.reset()
        self.addCleanup(procs.reset)
        gen = procs.pool_results(work, range(8), 2)
        self.assertEqual(next(gen), (0, "first", None))
        running.wait(30)
        # the interrupt lands where the consumer waits for results
        with self.assertRaises(KeyboardInterrupt):
            gen.throw(KeyboardInterrupt)
        self.assertEqual(sorted(started), [0, 1, 2])
        for proc in killed:
            self.assertIsNotNone(proc.poll())
        self.assertTrue(procs.CANCEL.is_set())
        with self.assertRaises(procs.Cancelled):
            procs.popen([sys.executable, "-c", "pass"])


class SetupOutcomeTest(RunnerR1Case):
    """M1: a setup that failed or hung is not cached as a good base."""

    def test_a_failed_setup_stops_the_run_and_is_redone_on_rerun(self):
        p = self.one_round(mode="error")
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertTrue(p.stderr.startswith("bench: "), p.stderr)
        self.assertRegex(p.stderr, r"setup with v[12]")
        self.assertNotIn("Traceback", p.stderr)
        self.assertEqual(self.records(), [])
        bases = os.path.join(self.out, "bases")
        self.assertEqual([n for n in os.listdir(bases) if not n.endswith(".tmp")], [])
        setups = jsonl(os.path.join(self.out, "setups.jsonl"))
        self.assertEqual(len(setups), 1)
        self.assertFalse(setups[0]["ok"])
        self.assertGreater(setups[0]["cost"], 0)  # the failed setup's money still counts toward --max-cost
        before = len(self.calls())
        p = self.one_round()  # a rerun with a working claude does the setup again
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertGreater(len(self.calls()), before + 3)
        self.assertEqual(len(self.records()), 3)
        self.assertTrue(all(s["ok"] for s in jsonl(os.path.join(self.out, "setups.jsonl"))[1:]))

    def test_a_hung_setup_is_not_cached(self):
        p = self.one_round("--timeout", "2", mode="hang")
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("timed out", p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        self.assertEqual([n for n in os.listdir(os.path.join(self.out, "bases")) if not n.endswith(".tmp")], [])
        self.assertTrue(jsonl(os.path.join(self.out, "setups.jsonl"))[0]["timed_out"])


class RefsAsCommitsTest(RunnerR1Case):
    """M2: refs are resolved to commits once; the commit keys resume, exports and bases."""

    def sha(self, ref):
        return git(self.plugin_repo, "rev-parse", f"{ref}^{{commit}}")

    def test_commits_are_recorded_and_ids_stay_the_same(self):
        p = self.one_round()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        with open(os.path.join(self.out, "plan.json"), encoding="utf-8") as f:
            plan = json.load(f)
        self.assertEqual(plan["commits"], {"previous": self.sha("v1"), "candidate": self.sha("v2")})
        recs = {r["id"]: r for r in self.records()}
        self.assertEqual(set(recs), {"alpha.previous.r1", "alpha.candidate.r1", "alpha.vanilla.r1"})
        self.assertEqual(recs["alpha.previous.r1"]["commit"], self.sha("v1"))
        self.assertEqual(recs["alpha.candidate.r1"]["commit"], self.sha("v2"))
        self.assertIsNone(recs["alpha.vanilla.r1"]["commit"])
        self.assertEqual({s["commit"] for s in jsonl(os.path.join(self.out, "setups.jsonl"))},
                         {self.sha("v1"), self.sha("v2")})
        self.assertEqual(sorted(os.listdir(os.path.join(self.out, "plugins"))), sorted([self.sha("v1"), self.sha("v2")]))
        p = self.bench("plan", *self.common(), "--runs", "1", "--features", "alpha", "--seed", "1")
        self.assertIn("alpha.previous.r1", p.stdout)

    def test_a_rerun_for_other_commits_is_refused(self):
        self.assertEqual(self.one_round().returncode, 0)
        calls = len(self.calls())
        with open(os.path.join(self.out, "plan.json"), encoding="utf-8") as f:
            plan_text = f.read()
        p = self.bench("run", "--previous", "v1", "--candidate", "v1", "--features-dir", self.features,
                       "--plugin-repo", self.plugin_repo, "--out", self.out, "--claude", self.fake, "--yes",
                       "--runs", "1", "--features", "alpha")
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertTrue(p.stderr.startswith("bench: "), p.stderr)
        self.assertIn("other commits", p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        self.assertEqual(len(self.calls()), calls)
        with open(os.path.join(self.out, "plan.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), plan_text)  # the old area's plan was not overwritten

    def test_a_moved_branch_is_refused_not_resumed_on_the_old_export(self):
        git(self.plugin_repo, "branch", "cand", "v2")
        args = ["run", "--previous", "v1", "--candidate", "cand", "--features-dir", self.features,
                "--plugin-repo", self.plugin_repo, "--out", self.out, "--claude", self.fake, "--yes", "--runs", "1",
                "--features", "alpha", "--jobs", "1"]
        self.assertEqual(self.bench(*args).returncode, 0)
        with open(os.path.join(self.plugin_repo, "new.txt"), "w", encoding="utf-8") as f:
            f.write("more\n")
        git(self.plugin_repo, "checkout", "-q", "cand")
        git(self.plugin_repo, "add", "-A")
        git(self.plugin_repo, "commit", "-qm", "later")
        calls = len(self.calls())
        p = self.bench(*args)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("other commits", p.stderr)
        self.assertEqual(len(self.calls()), calls)

    def test_exports_are_keyed_by_commit_so_two_refs_never_share_a_folder(self):
        # `a/b` and `a_b` were the same folder name
        for ref, body in (("rel/1", "first"), ("rel_1", "second")):
            with open(os.path.join(self.plugin_repo, "marker.txt"), "w", encoding="utf-8") as f:
                f.write(body)
            git(self.plugin_repo, "add", "-A")
            git(self.plugin_repo, "commit", "-qm", body)
            git(self.plugin_repo, "tag", ref)
        a = runner.export_plugin(self.plugin_repo, "rel/1", self.out, commit=self.sha("rel/1"))
        b = runner.export_plugin(self.plugin_repo, "rel_1", self.out, commit=self.sha("rel_1"))
        self.assertNotEqual(a, b)
        for dest, body in ((a, "first"), (b, "second")):
            with open(os.path.join(dest, "marker.txt"), encoding="utf-8") as f:
                self.assertEqual(f.read(), body)

    def test_a_missing_ref_still_exits_2_with_a_bench_line(self):
        p = self.bench("run", "--previous", "nope", "--candidate", "v2", "--features-dir", self.features,
                       "--plugin-repo", self.plugin_repo, "--out", self.out, "--claude", self.fake, "--yes")
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertTrue(p.stderr.startswith("bench: "), p.stderr)
        self.assertIn("nope", p.stderr)
        self.assertNotIn("Traceback", p.stderr)


class SpentTest(RunnerR1Case):
    """M4: a run with no cost counts its estimate toward --max-cost."""

    def test_spent_uses_the_plans_estimate_for_a_run_without_cost(self):
        os.makedirs(self.out)
        rows = [{"id": "a.vanilla.r1", "cost": 0.25, "estimate_usd": 0.1, "cost_source": "transcripts"},
                {"id": "a.previous.r1", "cost": None, "cost_source": "none", "estimate_usd": 2.0},
                {"id": "a.candidate.r1", "cost": None, "cost_source": "none"}]
        with open(os.path.join(self.out, "runs.jsonl"), "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        with open(os.path.join(self.out, "setups.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"key": "k", "cost": 0.5}) + "\n")
        r = runner.Runner([], self.out, self.plugin_repo)
        self.assertAlmostEqual(r.spent(), 0.25 + 2.0 + 0.5)


class UserPluginWarningTest(RunnerR1Case):
    """M9: warn, once, when the user's own settings enable an sdlc plugin."""

    def settings(self, plugins):
        with open(os.path.join(self.config_dir, "settings.json"), "w", encoding="utf-8") as f:
            json.dump({"enabledPlugins": plugins}, f)

    def warnings(self, p):
        return [line for line in p.stderr.splitlines() if "sdlc" in line and "plugin" in line]

    def test_run_warns_but_does_not_refuse(self):
        self.settings({"sdlc@sdlc-marketplace": True, "other@x": True})
        p = self.one_round()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        lines = self.warnings(p)
        self.assertEqual(len(lines), 1, p.stderr)
        self.assertTrue(lines[0].startswith("bench: "), lines[0])
        self.assertIn("sdlc@sdlc-marketplace", lines[0])

    def test_no_warning_when_disabled_or_absent(self):
        self.settings({"sdlc@sdlc-marketplace": False, "sdlcish@x": True})
        p = self.one_round()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.warnings(p), [], p.stderr)

    def test_judge_warns_too(self):
        self.settings({"sdlc@sdlc-marketplace": True})
        os.makedirs(self.out)
        with open(os.path.join(self.out, "runs.jsonl"), "w", encoding="utf-8") as f:
            f.write("")
        p = self.bench("judge", "--out", self.out, "--features-dir", self.features, "--claude", self.fake)
        self.assertEqual(len(self.warnings(p)), 1, p.stdout + p.stderr)
        self.assertNotIn("Traceback", p.stderr)

    def test_a_broken_settings_file_is_ignored(self):
        with open(os.path.join(self.config_dir, "settings.json"), "w", encoding="utf-8") as f:
            f.write("{not json")
        p = self.one_round()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.warnings(p), [])


if __name__ == "__main__":
    unittest.main()
