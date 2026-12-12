"""bench, review round 3: every wait can be interrupted (R3-M1), a slash-command prompt goes in argv and a setup that
left no `.sdlc/` is a failed setup (R3-M2, R3-L5), the pid record is written whole (R3-L2), a second signal during
cleanup does nothing (R3-L6), a closed stdin on a failed write (F-b). None needs node, pnpm or a login."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from bench_helpers import BenchCase, git
from helpers import rmtree

from bench import bench as bench_cli
from bench import features as features_mod
from bench import procs, runner
from test_bench_runner_r1 import RunnerR1Case, jsonl

SLEEP = [sys.executable, "-c", "import time; time.sleep(60)"]
POSIX = unittest.skipUnless(os.name == "posix", "process groups and signals are POSIX")


class InterruptibleWaitTest(unittest.TestCase):
    """R3-M1: `procs.wait` wakes every POLL seconds, so a cancel (or Ctrl-C) is seen on every platform; `procs.run` is
    one communicate (R4-H1: slicing it dropped the rest of a large input) and sees a cancel when the child is killed."""

    def setUp(self):
        procs.reset()
        self.addCleanup(procs.reset)

    def cancel_soon(self, delay=0.3):
        timer = threading.Timer(delay, procs.CANCEL.set)  # the flag alone: no cancel_all kills the child for us
        timer.start()
        self.addCleanup(timer.cancel)

    def test_wait_returns_promptly_when_cancel_is_set_mid_wait(self):
        proc = procs.popen(SLEEP)
        self.cancel_soon()
        t0 = time.monotonic()
        with self.assertRaises(procs.Cancelled):
            procs.wait(proc, 60)
        self.assertLess(time.monotonic() - t0, 10)
        self.assertIsNotNone(proc.poll(), "the child must be killed, not left running")

    def test_wait_with_no_timeout_is_interruptible_too(self):
        proc = procs.popen(SLEEP)
        self.cancel_soon()
        t0 = time.monotonic()
        with self.assertRaises(procs.Cancelled):
            procs.wait(proc)
        self.assertLess(time.monotonic() - t0, 10)
        self.assertIsNotNone(proc.poll())

    def test_wait_still_times_out_and_kills_the_group(self):
        proc = procs.popen(SLEEP)
        t0 = time.monotonic()
        code, timed_out = procs.wait(proc, 1)
        self.assertTrue(timed_out)
        self.assertNotEqual(code, 0)
        self.assertLess(time.monotonic() - t0, 10)
        self.assertIsNotNone(proc.poll())

    def test_wait_returns_the_exit_code_of_a_child_that_outlasts_several_polls(self):
        proc = procs.popen([sys.executable, "-c", "import time; time.sleep(1.3); raise SystemExit(3)"])
        self.assertEqual(procs.wait(proc, 30), (3, False))

    def test_run_raises_cancelled_when_cancel_all_killed_the_child(self):
        timer = threading.Timer(0.3, procs.cancel_all)  # what Ctrl-C's cleanup does: the flag and the kill
        timer.start()
        self.addCleanup(timer.cancel)
        t0 = time.monotonic()
        with self.assertRaises(procs.Cancelled):
            procs.run(SLEEP, timeout=60)
        self.assertLess(time.monotonic() - t0, 10)

    def test_run_still_times_out_with_the_real_timeout(self):
        t0 = time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired) as cm:
            procs.run(SLEEP, timeout=1)
        self.assertEqual(cm.exception.timeout, 1)
        self.assertLess(time.monotonic() - t0, 10)

    def test_run_gives_a_child_that_reads_late_all_of_a_large_input(self):
        """R4-H1: the whole input is handed over by one communicate; a sliced one dropped it after the first slice."""
        code = ("import sys, time; time.sleep(1.3); d = sys.stdin.buffer.read(); "
                "sys.stdout.buffer.write(str(len(d)).encode())")
        t0 = time.monotonic()
        p = procs.run([sys.executable, "-c", code], input=b"x" * 200000, timeout=30)
        self.assertEqual((p.returncode, p.stdout), (0, b"200000"))
        self.assertLess(time.monotonic() - t0, 20)

    def test_run_collects_output_and_decodes_text(self):
        p = procs.run([sys.executable, "-c", "import time; time.sleep(1.1); print('hi')"], text=True)
        self.assertEqual(p.stdout.strip(), "hi")


class PidRecordWholeTest(unittest.TestCase):
    """R3-L2: the record appears complete or not at all."""

    def setUp(self):
        procs.reset()
        self.addCleanup(procs.reset)
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-bench-pid3-"))
        self.addCleanup(rmtree, self.tmp)

    def test_the_record_is_written_to_a_temp_name_in_the_same_folder_then_replaced(self):
        pidfile = os.path.join(self.tmp, procs.PIDFILE)
        seen, real = [], os.replace

        def spy(src, dst):
            with open(src, encoding="utf-8") as f:
                seen.append((src, dst, json.load(f), os.path.exists(dst)))
            return real(src, dst)

        with mock.patch.object(procs.os, "replace", spy):
            proc = procs.popen(SLEEP, pidfile=pidfile)
        self.addCleanup(proc.wait)
        self.addCleanup(procs.kill_tree, proc)
        self.addCleanup(procs._release, proc)
        self.assertEqual(len(seen), 1)
        src, dst, rec, dst_existed = seen[0]
        self.assertEqual(dst, pidfile)
        self.assertNotEqual(src, pidfile)
        self.assertEqual(os.path.dirname(src), self.tmp)
        self.assertEqual(rec["pid"], proc.pid)  # whole when it was moved into place
        self.assertFalse(dst_existed)
        with open(pidfile, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["pid"], proc.pid)
        self.assertEqual(os.listdir(self.tmp), [procs.PIDFILE])

    def test_a_failed_write_leaves_neither_record_nor_temp_file(self):
        pidfile = os.path.join(self.tmp, procs.PIDFILE)
        with mock.patch.object(procs.os, "replace", side_effect=OSError("denied")):
            proc = procs.popen(SLEEP, pidfile=pidfile)
        self.addCleanup(proc.wait)
        self.addCleanup(procs.kill_tree, proc)
        self.addCleanup(procs._release, proc)
        self.assertEqual(os.listdir(self.tmp), [])


class SignalHandlerTest(unittest.TestCase):
    """R3-L6: once the batch is cancelled, a second signal does nothing: cleanup runs to the end."""

    def setUp(self):
        procs.reset()
        self.addCleanup(procs.reset)

    def test_the_handler_raises_once_and_then_does_nothing(self):
        with self.assertRaises(KeyboardInterrupt):
            bench_cli.on_signal(15, None)
        self.assertTrue(procs.CANCEL.is_set())  # set before the raise: a second signal during the cleanup is ignored
        self.assertIsNone(bench_cli.on_signal(15, None))
        self.assertIsNone(bench_cli.on_signal(2, None))

    def test_sigint_uses_the_same_handler(self):
        handlers = {}
        with mock.patch.object(bench_cli.signal, "signal", lambda n, h: handlers.__setitem__(n, h)), \
                contextlib.redirect_stderr(io.StringIO()):
            bench_cli.main(["plan", "--previous", "a", "--candidate", "b", "--features-dir", "/nonexistent"])
        self.assertIs(handlers[bench_cli.signal.SIGINT], bench_cli.on_signal)


class StdinClosedOnFailedWriteTest(BenchCase):
    """F-b: a write that fails (the child exited before reading) still closes our end of the pipe."""

    def test_stdin_is_closed_when_the_write_fails(self):
        class Stdin:
            closed = False

            def write(self, data):
                raise BrokenPipeError

            def close(self):
                Stdin.closed = True
                raise BrokenPipeError  # a flush of the unsent data fails again: close() must still run, and not raise

        class Proc:
            stdin = Stdin()
            pid = 1

        run_dir = os.path.join(self.tmp, "rd")
        os.makedirs(run_dir)
        with mock.patch.object(runner.procs, "popen", return_value=Proc()), \
                mock.patch.object(runner.procs, "wait", return_value=(1, False)):
            runner.call_claude(self.fake, self.tmp, "Add it.", None, "m", 30, run_dir)
        self.assertTrue(Stdin.closed)


class PromptPlacementTest(BenchCase):
    """R3-M2: a slash-command prompt is the `-p` argument; any other prompt is on stdin."""

    def call(self, prompt, plugin=None, claude=None):
        run_dir = tempfile.mkdtemp(dir=self.tmp)
        env = {"FAKE_LOG": self.log, "FAKE_MODE": "question", "CLAUDE_CONFIG_DIR": self.config_dir}
        with mock.patch.dict(os.environ, env):
            return runner.call_claude(claude or self.fake, self.tmp, prompt, plugin, "m", 30, run_dir)

    def test_a_slash_command_goes_as_the_p_argument_and_a_plain_request_on_stdin(self):
        self.call("/sdlc:start Fix the total, 100% sure.")
        self.call("/sdlc:setup")
        self.call("Add a thing.")
        start, setup, vanilla = self.calls()
        for call, prompt in ((start, "/sdlc:start Fix the total, 100% sure."), (setup, "/sdlc:setup")):
            self.assertEqual(call["prompt"], prompt)
            self.assertEqual(call["argv"][call["argv"].index("-p") + 1], prompt)
            self.assertEqual(call["stdin"], "")  # nothing was sent on stdin
        self.assertEqual(vanilla["prompt"], "Add a thing.")
        self.assertEqual(vanilla["argv"][vanilla["argv"].index("-p") + 1], "--model")
        self.assertEqual(vanilla["stdin"], "Add a thing.")

    def test_a_slash_command_run_with_a_plugin_keeps_the_prompt_right_after_p(self):
        self.call("/sdlc:start x", plugin=self.tmp)
        argv = self.calls()[0]["argv"]
        self.assertEqual(argv[argv.index("-p") + 1], "/sdlc:start x")
        self.assertEqual(argv[argv.index("--plugin-dir") + 1], self.tmp)

    def windows_call(self, prompt, plugin=None, claude="C:\\bin\\claude.cmd"):
        run_dir = os.path.join(self.tmp, "wd")
        os.makedirs(run_dir, exist_ok=True)
        with mock.patch.object(runner.os, "name", "nt"), \
                mock.patch.object(runner.procs, "popen", side_effect=OSError("stub")) as popen:
            try:
                runner.call_claude(claude, self.tmp, prompt, plugin, "m", 30, run_dir)
            finally:
                self.popen = popen

    def test_on_windows_a_cmd_claude_refuses_an_argv_prompt_with_a_cmd_metacharacter(self):
        for bad in ('"', "%", "^", "&", "|", "<", ">", "!", "\n"):
            with self.subTest(char=repr(bad)):
                with self.assertRaises(runner.RunError) as cm:
                    self.windows_call(f"/sdlc:start fix a{bad}b")
                self.assertIn("cmd.exe", str(cm.exception))
                self.popen.assert_not_called()

    def test_on_windows_a_cmd_claude_refuses_a_plugin_dir_with_a_metacharacter(self):
        with self.assertRaises(runner.RunError) as cm:
            self.windows_call("/sdlc:setup", plugin="C:\\Users\\A&B\\plugins\\x")
        self.assertIn("--plugin-dir", str(cm.exception))
        self.popen.assert_not_called()

    def test_on_windows_only_the_argv_is_checked_and_only_for_a_cmd_or_bat(self):
        with self.assertRaises(runner.RunError) as cm:  # a plain prompt is on stdin: any character goes
            self.windows_call('Fix "100%" & more\n')
        self.assertIn("can't start", str(cm.exception))
        self.popen.assert_called_once()
        for claude in ("C:\\bin\\claude.exe", "C:\\bin\\claude.BAT"):
            with self.assertRaises(runner.RunError) as cm:
                self.windows_call("/sdlc:start a & b", plugin="C:\\A&B", claude=claude)
            self.assertEqual("cmd.exe" in str(cm.exception), claude.lower().endswith(".bat"), claude)


class SetupLeftNothingTest(RunnerR1Case):
    """R3-M2: a setup that finished but left no `.sdlc/` didn't set the repo up."""

    def test_setup_problem_counts_a_repo_without_sdlc_as_failed(self):
        repo = os.path.join(self.tmp, "repo")
        os.makedirs(repo)
        ok = {"subtype": "success", "is_error": False}
        self.assertEqual(runner.setup_problem(ok, 0, False, repo), "/sdlc:setup left no .sdlc/")
        os.makedirs(os.path.join(repo, ".sdlc"))
        self.assertIsNone(runner.setup_problem(ok, 0, False, repo))
        self.assertIsNone(runner.setup_problem(ok, 0, False))  # no repo given: the earlier checks only
        self.assertEqual(runner.setup_problem(None, 1, False, repo), "no result (exit 1)")  # the earlier reason first

    def test_a_setup_that_leaves_no_sdlc_folder_is_not_cached_and_exits_2(self):
        p = self.one_round(FAKE_NO_SDLC="1")
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("left no .sdlc/", p.stderr)
        self.assertEqual(self.records(), [])
        line = jsonl(os.path.join(self.out, "setups.jsonl"))[0]
        self.assertFalse(line["ok"])
        self.assertEqual(line["problem"], "/sdlc:setup left no .sdlc/")
        self.assertEqual([d for d in os.listdir(os.path.join(self.out, "bases")) if not d.endswith(".tmp")], [])

    def test_a_setup_that_creates_it_is_cached(self):
        p = self.one_round()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        bases = os.path.join(self.out, "bases")
        sdlc = [k for k in os.listdir(bases) if k.startswith("sdlc-")]
        self.assertTrue(sdlc)
        for k in sdlc:
            self.assertTrue(os.path.isdir(os.path.join(bases, k, "repo", ".sdlc")))


class FolderHeldTest(RunnerR1Case):
    """R4-H2: a run or setup folder that can't be removed (a live orphan holds it on Windows) is a `bench:` message,
    never a traceback."""

    def make_runner(self):
        return runner.Runner(features_mod.load(self.features), self.out, self.plugin_repo, claude=self.fake,
                             transcripts_root=os.path.join(self.config_dir, "projects"))

    def assert_names_folder(self, cm, folder):
        msg = str(cm.exception)
        self.assertIn(folder, msg)
        self.assertIn("process", msg)
        self.assertIn("still", msg)

    def test_run_one_names_the_run_folder_it_cannot_remove(self):
        r = self.make_runner()
        cell = {"id": "alpha.vanilla.r1", "feature": "alpha", "arm": "vanilla", "ref": None, "round": 1,
                "commit": None, "estimate_usd": 0.1}
        run_dir = os.path.join(self.out, "runs", "alpha.vanilla.r1")
        os.makedirs(run_dir)
        with mock.patch.object(runner, "_rmtree", side_effect=PermissionError(13, "in use")):
            with self.assertRaises(runner.RunError) as cm:
                r.run_one(cell, self.tmp)
        self.assert_names_folder(cm, run_dir)

    def test_base_names_the_tmp_folder_it_cannot_remove(self):
        r = self.make_runner()
        feature = r.features["alpha"]
        with mock.patch.object(runner, "_rmtree", side_effect=PermissionError(13, "in use")):
            with self.assertRaises(runner.RunError) as cm:
                r.base(feature, "previous", "v1", git(self.plugin_repo, "rev-parse", "v1^{commit}"))
        self.assertIn(".tmp", str(cm.exception))
        self.assertIn(os.path.join(self.out, "bases"), str(cm.exception))
        self.assertIn("still", str(cm.exception))

    def run_main(self, *argv):
        err = io.StringIO()
        with mock.patch.object(bench_cli.signal, "signal"), contextlib.redirect_stderr(err), \
                contextlib.redirect_stdout(io.StringIO()):
            code = bench_cli.main(list(argv))
        return code, err.getvalue()

    def test_main_turns_a_held_folder_into_a_bench_line_and_exit_2(self):
        with mock.patch.object(runner, "_rmtree", side_effect=PermissionError(13, "in use")):
            code, err = self.run_main("run", *self.common(), "--out", self.out, "--claude", self.fake, "--tier",
                                      "release", "--seed", "1", "--yes", "--runs", "1", "--features", "alpha",
                                      "--jobs", "1")
        self.assertEqual(code, 2, err)
        self.assertTrue(err.startswith("bench: "), err)
        self.assertNotIn("Traceback", err)

    def test_main_turns_any_uncaught_oserror_into_a_bench_line_and_exit_2(self):
        with mock.patch.object(bench_cli, "cmd_plan", side_effect=OSError(28, "No space left on device")):
            code, err = self.run_main("plan", "--previous", "a", "--candidate", "b", "--features-dir", self.features)
        self.assertEqual(code, 2, err)
        self.assertIn("bench: ", err)
        self.assertIn("No space left", err)
        self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main()
