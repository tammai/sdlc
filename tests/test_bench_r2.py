"""bench, review round 2: a child never outlives its parent (R2-H1, R2-H2, R2-L1), the spend cap counts a setup with no
cost (R2-L2), `new_tests` leaves the workflow's own files out (R2-L3), the prompt goes on stdin (R2-L4) and
check-features names mutants that fail exactly the same hidden tests (R2-M1). None needs node, pnpm or a login."""
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from concurrent import futures
from unittest import mock

from bench_helpers import BenchCase, git
from helpers import rmtree
import test_bench_features as _features
from test_bench_mutation import PY, REFERENCE, ScoreCase
from test_bench_runner_r1 import RunnerR1Case, alive, jsonl, read_line

from bench import features as features_mod
from bench import hidden as hidden_mod
from bench import procs, runner
from bench.schedule import safe

SLEEP = [sys.executable, "-c", "import time; time.sleep(60)"]
POSIX = unittest.skipUnless(os.name == "posix", "process groups and signals are POSIX")


class PoolTest(unittest.TestCase):
    """R2-H2 (the main thread must be able to see Ctrl-C) and R2-L1 (cancel on every way out but completion)."""

    def setUp(self):
        procs.reset()
        self.addCleanup(procs.reset)

    def test_a_new_process_group_is_asked_for_per_platform(self):
        with mock.patch.object(procs.os, "name", "nt"):
            kw = procs._group_kwargs()
        self.assertEqual(kw, {"creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200)})
        with mock.patch.object(procs.os, "name", "posix"):
            self.assertEqual(procs._group_kwargs(), {"start_new_session": True})

    def test_the_pool_waits_with_a_timeout_so_the_main_thread_sees_an_interrupt(self):
        calls, real = [], futures.wait

        def fake_wait(fs, timeout=None, return_when=futures.ALL_COMPLETED):
            calls.append((timeout, return_when))
            if len(calls) >= 2:
                raise KeyboardInterrupt
            return real(fs, timeout=timeout, return_when=return_when)

        def work(_):
            procs.wait(procs.popen(SLEEP), 60)

        with mock.patch.object(procs.futures, "wait", fake_wait):
            gen = procs.pool_results(work, range(2), 2)
            with self.assertRaises(KeyboardInterrupt):
                next(gen)
        self.assertTrue(all(t is not None and t > 0 for t, _ in calls), calls)
        self.assertTrue(all(rw == futures.FIRST_COMPLETED for _, rw in calls), calls)
        self.assertTrue(procs.CANCEL.is_set())

    def test_leaving_the_loop_early_cancels_the_running_children(self):
        box, up = [], threading.Barrier(2)

        def work(item):
            if item == 0:
                raise ValueError("boom")
            proc = procs.popen([sys.executable, "-c", "import time; time.sleep(8)"])
            box.append(proc)
            up.wait(30)
            procs.wait(proc, 30)

        gen = procs.pool_results(work, range(2), 2)
        item, value, error = next(gen)
        self.assertIsInstance(error, ValueError)
        up.wait(30)  # the second item's child is running
        started = time.time()
        gen.close()  # what leaving the loop does to the generator (GeneratorExit)
        self.assertTrue(procs.CANCEL.is_set())
        self.assertIsNotNone(box[0].poll())
        self.assertLess(time.time() - started, 6, "close() waited for the running child instead of killing it")

    def test_a_consumer_that_reraises_an_items_error_cancels_the_rest(self):
        box, up = [], threading.Barrier(2)

        def work(item):
            if item == 0:
                raise ValueError("boom")
            proc = procs.popen([sys.executable, "-c", "import time; time.sleep(8)"])
            box.append(proc)
            up.wait(30)
            procs.wait(proc, 30)

        def consume():
            for _, _, error in procs.pool_results(work, range(2), 2):
                if error is not None:
                    up.wait(30)
                    raise error

        with self.assertRaises(ValueError):
            consume()
        self.assertTrue(procs.CANCEL.is_set())
        self.assertIsNotNone(box[0].poll())

    def test_normal_completion_does_not_cancel(self):
        got = sorted(v for _, v, _ in procs.pool_results(lambda i: i * 2, range(4), 2))
        self.assertEqual(got, [0, 2, 4, 6])
        self.assertFalse(procs.CANCEL.is_set())


class PidFileTest(unittest.TestCase):
    """R2-H1: a child's process group is written down when it starts; `reap` kills it if it is still alive."""

    def setUp(self):
        procs.reset()
        self.addCleanup(procs.reset)
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-bench-pid-"))
        self.addCleanup(rmtree, self.tmp)
        self.pidfile = os.path.join(self.tmp, "child.pid")

    def spawn(self):
        proc = subprocess.Popen(SLEEP, start_new_session=True)
        self.addCleanup(lambda: (proc.poll() is None and proc.kill(), proc.wait()))
        return proc

    def record(self, pid, started):
        with open(self.pidfile, "w", encoding="utf-8") as f:
            json.dump({"pid": pid, "started": started}, f)

    @POSIX
    def test_popen_records_the_group(self):
        proc = procs.popen(SLEEP, pidfile=self.pidfile)
        self.addCleanup(procs._release, proc)
        self.addCleanup(proc.wait)
        self.addCleanup(procs.kill_tree, proc)
        with open(self.pidfile, encoding="utf-8") as f:
            rec = json.load(f)
        self.assertEqual(rec["pid"], proc.pid)
        self.assertLess(abs(rec["started"] - time.time()), 30)

    @POSIX
    def test_reap_kills_a_live_group_and_removes_the_record(self):
        proc = self.spawn()
        self.record(proc.pid, time.time())
        self.assertTrue(procs.reap(self.pidfile))
        self.assertIsNotNone(proc.wait(10))
        self.assertFalse(os.path.exists(self.pidfile))

    @POSIX
    def test_reap_leaves_a_process_that_started_at_another_time(self):
        proc = self.spawn()
        self.record(proc.pid, time.time() - 3600)  # the recorded child is long gone: this pid is somebody else's
        self.assertFalse(procs.reap(self.pidfile))
        self.assertIsNone(proc.poll())
        self.assertFalse(os.path.exists(self.pidfile))

    @POSIX
    def test_reap_never_kills_our_own_group(self):
        self.record(os.getpgrp(), time.time())
        self.assertFalse(procs.reap(self.pidfile))

    @POSIX
    def test_reap_of_a_dead_group_a_missing_or_a_broken_record_is_false(self):
        proc = self.spawn()
        proc.kill()
        proc.wait()
        self.record(proc.pid, time.time())
        self.assertFalse(procs.reap(self.pidfile))
        self.assertFalse(procs.reap(os.path.join(self.tmp, "nope")))
        with open(self.pidfile, "w", encoding="utf-8") as f:
            f.write("{not json")
        self.assertFalse(procs.reap(self.pidfile))
        self.record("x", "y")
        self.assertFalse(procs.reap(self.pidfile))

    def test_on_windows_nothing_is_killed_and_the_record_is_removed(self):
        self.record(4242, time.time())
        with mock.patch.object(procs.os, "name", "nt"), mock.patch.object(procs.subprocess, "run") as run, \
                mock.patch.object(procs, "_kill_group") as kill:
            self.assertFalse(procs.reap(self.pidfile))
        run.assert_not_called()  # no taskkill
        kill.assert_not_called()
        self.assertFalse(os.path.exists(self.pidfile))


class OrphanBeforeRedoTest(RunnerR1Case):
    """R2-H1: before a run folder or a setup's tmp folder is removed, the group an earlier bench.py left in it dies."""

    def make_runner(self):
        feats = features_mod.load(self.features)
        return runner.Runner(feats, self.out, self.plugin_repo, claude=self.fake,
                             transcripts_root=os.path.join(self.config_dir, "projects"))

    def orphan(self, folder):
        os.makedirs(folder, exist_ok=True)
        proc = procs.popen(SLEEP, pidfile=os.path.join(folder, procs.PIDFILE))
        self.addCleanup(procs._release, proc)
        self.addCleanup(proc.wait)
        self.addCleanup(procs.kill_tree, proc)
        return proc

    @POSIX
    def test_run_one_kills_the_orphan_before_it_redoes_the_run(self):
        cell = {"id": "alpha.vanilla.r1", "feature": "alpha", "arm": "vanilla", "ref": None, "round": 1,
                "commit": None, "estimate_usd": 0.1}
        r = self.make_runner()
        base = os.path.join(self.tmp, "base")
        os.makedirs(base)
        with open(os.path.join(base, "README.md"), "w", encoding="utf-8") as f:
            f.write("x\n")
        git(base, "init", "-q")
        git(base, "add", "-A")
        git(base, "commit", "-qm", "seed")
        orphan = self.orphan(os.path.join(self.out, "runs", safe(cell["id"])))
        seen = []

        def fake_call(claude, cwd, prompt, plugin, model, timeout, run_dir):
            seen.append(orphan.poll() is not None or not alive(orphan.pid))
            return None, 0, False, 0.1

        with mock.patch.object(runner, "call_claude", fake_call):
            r.run_one(cell, base)
        self.assertEqual(seen, [True], "the orphan was still alive when the run was redone")

    @POSIX
    def test_base_kills_the_orphan_before_it_redoes_the_setup(self):
        r = self.make_runner()
        feature = r.features["alpha"]
        orphans = []

        def fake_call(claude, cwd, prompt, plugin, model, timeout, run_dir):
            orphans.append(not alive(orphan.pid))
            return None, 0, False, 0.1  # a setup with no result: base() raises, which ends this test

        # the tmp folder base() is about to remove for this key
        key = runner.arm_kind("previous") + "-" + self.sha("v1")[:12] + "-" + runner.tree_hash(feature["repo_dir"])
        orphan = self.orphan(os.path.join(self.out, "bases", key + ".tmp"))
        with mock.patch.object(runner, "call_claude", fake_call):
            with self.assertRaises(runner.RunError):
                r.base(feature, "previous", "v1", self.sha("v1"))
        self.assertEqual(orphans, [True])

    def sha(self, ref):
        return git(self.plugin_repo, "rev-parse", f"{ref}^{{commit}}")

    def start_and_wait_ready(self, *extra, signal_to_send=None, **env):
        """bench.py run, started with a claude that hangs in the work (not the setups); returns (process, pids)."""
        fifo = os.path.join(self.tmp, "ready")
        os.mkfifo(fifo)
        proc = self.bench_popen("run", *self.common(), "--out", self.out, "--claude", self.fake, "--tier", "release",
                                "--seed", "1", "--yes", "--runs", "1", "--features", "alpha", "--jobs", "1",
                                mode="hang-runs", FAKE_READY=fifo, **env)
        self.addCleanup(lambda: proc.poll() is None and proc.kill())
        box = []
        reader = threading.Thread(target=lambda: box.append(read_line(fifo)), daemon=True)
        reader.start()
        reader.join(60)
        self.assertTrue(box, "the first run never started")
        child, grandchild = (int(x) for x in box[0].split())
        self.assertTrue(alive(child) and alive(grandchild))
        return proc, child, grandchild

    @POSIX
    def test_a_sigkilled_bench_leaves_an_orphan_that_the_rerun_kills_and_does_not_pay_for(self):
        release = os.path.join(self.tmp, "release")
        os.mkfifo(release)
        proc, child, grandchild = self.start_and_wait_ready(FAKE_RELEASE=release)
        proc.kill()  # nothing can be caught: the claude run is now an orphan
        proc.communicate()
        self.assertTrue(alive(child) and alive(grandchild), "the children should survive a SIGKILLed parent here")
        self.assertEqual(self.records(), [])
        p = self.run_bench("--yes", "--runs", "1", "--features", "alpha", "--jobs", "1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertFalse(alive(child), "the orphaned claude run outlived the rerun")
        self.assertFalse(alive(grandchild), "a child of the orphaned claude run outlived the rerun")
        with self.assertRaises(OSError):  # nobody is blocked reading the release pipe any more
            os.close(os.open(release, os.O_WRONLY | os.O_NONBLOCK))
        recs = self.records()
        self.assertEqual(len(recs), 3)
        for rec in recs:
            self.assertEqual(rec["api_calls"], 1, rec["id"])  # only this attempt's one transcript row

    @POSIX
    def test_sighup_stops_the_batch_like_sigint(self):
        proc, child, grandchild = self.start_and_wait_ready()
        proc.send_signal(signal.SIGHUP)  # the terminal went away
        out, err = proc.communicate(timeout=60)
        self.assertEqual(proc.returncode, 130, out + err)
        self.assertIn("bench: ", err)
        self.assertNotIn("Traceback", err)
        self.assertFalse(alive(child), "the claude run outlived bench.py")
        self.assertFalse(alive(grandchild), "a child of the claude run outlived bench.py")
        self.assertEqual(self.records(), [])

    @POSIX
    def test_sigquit_stops_the_batch_too(self):
        proc, child, grandchild = self.start_and_wait_ready()
        proc.send_signal(signal.SIGQUIT)
        out, err = proc.communicate(timeout=60)
        self.assertEqual(proc.returncode, 130, out + err)
        self.assertFalse(alive(child))
        self.assertFalse(alive(grandchild))

    @POSIX
    def test_a_finished_run_leaves_no_pid_record_behind(self):
        p = self.run_bench("--yes", "--runs", "1", "--features", "alpha", "--jobs", "1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        for dirpath, _, names in os.walk(self.out):
            self.assertNotIn(procs.PIDFILE, names, dirpath)


class SetupSpendTest(RunnerR1Case):
    """R2-L2: a setup line with no cost counts its estimate toward --max-cost."""

    def test_spent_uses_a_setup_lines_estimate_when_it_has_no_cost(self):
        os.makedirs(self.out)
        with open(os.path.join(self.out, "setups.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"key": "a", "cost": None, "estimate_usd": 1.2}) + "\n")
            f.write(json.dumps({"key": "b", "cost": 0.4, "estimate_usd": 1.2}) + "\n")
        self.assertAlmostEqual(runner.Runner([], self.out, self.plugin_repo).spent(), 1.6)

    def test_a_hung_setup_with_no_transcript_is_recorded_with_the_features_estimate(self):
        p = self.one_round("--timeout", "2", mode="hang")
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        line = jsonl(os.path.join(self.out, "setups.jsonl"))[0]
        self.assertIsNone(line["cost"])
        self.assertEqual(line["estimate_usd"], 1.0)  # alpha's sdlc estimate
        r = runner.Runner(features_mod.load(self.features), self.out, self.plugin_repo)
        self.assertAlmostEqual(r.spent(), 1.0)


class PromptOnStdinTest(BenchCase):
    """R2-L4: a plain request never goes through argv (cmd.exe would reinterpret its quotes, % and ^ on Windows).
    A slash-command prompt does (BENCH-07 review r3, M2): see tests/test_bench_r3.py."""

    def test_call_claude_sends_the_prompt_on_stdin_byte_for_byte(self):
        prompt = 'Fix "100%" of the %PATH% ^ & | < > bug\nsecond line — Đồ án'
        run_dir = os.path.join(self.tmp, "rd")
        os.makedirs(run_dir)
        env = {"FAKE_LOG": self.log, "FAKE_MODE": "question", "CLAUDE_CONFIG_DIR": self.config_dir}
        with mock.patch.dict(os.environ, env):
            result, code, timed_out, _ = runner.call_claude(self.fake, self.tmp, prompt, None, "m", 30, run_dir)
        self.assertEqual((code, timed_out), (0, False))
        self.assertEqual(result["result"], "Which option do you want?")
        call = self.calls()[0]
        self.assertEqual(call["prompt"], prompt)
        self.assertNotIn(prompt, call["argv"])
        self.assertFalse(any("PATH" in a or "second line" in a for a in call["argv"]), call["argv"])
        self.assertEqual(call["argv"][call["argv"].index("-p") + 1], "--model")  # -p alone, as judge.ask does


class NewTestsTest(ScoreCase):
    """R2-L3: a workflow file that looks like a test is not a run's test."""

    def test_a_sdlc_file_named_like_a_test_does_not_make_a_run_scored(self):
        self.make_calc_feature()
        self.make_run("wf", {"calc.py": REFERENCE, ".sdlc/x/test_plan.md": "plan\n",
                             ".claude/tests/notes.md": "n\n"})
        self.score()
        m = self.scores()["wf"]["mutation"]
        self.assertEqual(m["na_reason"], "no tests")
        self.assertIsNone(m["score"])


def vitest_report_script(count):
    """A hidden-test script: `double(i) == 2 * i` for i in 1..count, reported like vitest's JSON, per test name."""
    return ("import json, sys\nfrom calc import double\n"
            f"res = {{f't{{i}}': double(i) == 2 * i for i in range(1, {count + 1})}}\n"
            "json.dump({'numPassedTests': sum(res.values()), 'numTotalTests': len(res), 'testResults': [{"
            "'assertionResults': [{'fullName': k, 'status': 'passed' if v else 'failed'} for k, v in res.items()]}]}, "
            "open(sys.argv[1], 'w'))\nsys.exit(0 if all(res.values()) else 1)\n")


class DistinctMutantsTest(BenchCase):
    """R2-M1: two mutants that fail exactly the same hidden tests are one defect counted twice; check-features says so."""

    toy = _features.CheckFeaturesTest.toy
    write = _features.CheckFeaturesTest.write
    COUNT = 8

    def fixture(self, extra=None):
        # 15 mutants, each wrong on its own set of inputs (8 singles and 7 pairs): 15 distinct failing sets
        sets = [(i,) for i in range(1, 9)] + [(i, i + 1) for i in range(1, 8)]
        mutants = {f"{n:02d}-wrong-on-{'-'.join(map(str, s))}":
                   f"def double(x):\n    return 0 if x in {set(s)!r} else x * 2\n" for n, s in enumerate(sets, 1)}
        mutants.update(extra or {})
        d = self.toy(mutants=mutants)
        self.write(os.path.join(d, "toy"), "hidden/hidden_check.py", vitest_report_script(self.COUNT))
        fj = os.path.join(d, "toy", "feature.json")
        with open(fj, encoding="utf-8") as f:
            data = json.load(f)
        data["hidden"] = {"files": {"run_hidden.py": "hidden/hidden_check.py"}, "report": "vitest", "count": self.COUNT,
                          "command": [PY, "-c", "import os, runpy, sys; sys.path.insert(0, os.getcwd()); "
                                      "assert os.path.isdir('installed'); sys.argv = ['x', sys.argv[1]]; "
                                      "runpy.run_path('run_hidden.py', run_name='__main__')", "{report}"]}
        with open(fj, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return d

    def test_distinct_mutants_pass(self):
        p = self.bench("check-features", "--features-dir", self.fixture())
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_a_clone_is_named_with_the_mutant_it_copies_and_fails(self):
        d = self.fixture({"16-clone-of-1": "def double(x):\n    return 0 if x == 1 else x * 2\n"})
        p = self.bench("check-features", "--features-dir", d)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("01-wrong-on-1", p.stdout)
        self.assertIn("16-clone-of-1", p.stdout)
        self.assertIn("same hidden tests", p.stdout)
        self.assertNotIn("02-wrong-on-2", p.stdout)
        self.assertNotIn("Traceback", p.stderr)

    def test_the_reader_returns_the_names_of_the_failed_tests(self):
        tmp = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-bench-hr-"))
        self.addCleanup(rmtree, tmp)
        self.write(tmp, "feat/hidden/run.py", "import json, sys\njson.dump({'numPassedTests': 1, 'numTotalTests': 2, "
                   "'testResults': [{'assertionResults': [{'fullName': 'a b', 'status': 'passed'}, "
                   "{'fullName': 'c d', 'status': 'failed'}]}]}, open(sys.argv[1], 'w'))\n")
        feature = {"name": "feat", "dir": os.path.join(tmp, "feat"),
                   "hidden": {"files": {"run.py": "hidden/run.py"}, "command": [PY, "run.py", "{report}"],
                              "report": "vitest", "count": 2}}
        repo = os.path.join(tmp, "repo")
        os.makedirs(repo)
        got = hidden_mod.read(feature, repo, os.path.join(tmp, "r.json"), lambda argv, cwd: subprocess.run(argv, cwd=cwd).returncode)
        self.assertEqual(got["failed"], ["c d"])


if __name__ == "__main__":
    unittest.main()
