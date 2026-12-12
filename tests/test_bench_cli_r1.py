"""bench.py, review round 1: output that survives a cp1252 pipe (H4) and every spawn resolving its program (M3)."""
import glob
import json
import os
import re
import stat
import sys
import unittest
from unittest import mock

from bench_helpers import BENCH, FAKE_CLAUDE, BenchCase
from helpers import PLUGIN_ROOT

from bench import check_features, judge, mutation, procs, runner


class NonAsciiOutputTest(BenchCase):
    """H4: the suite's bench.py children run with PYTHONIOENCODING=cp1252 and no PYTHONUTF8 (bench_helpers)."""

    def toy_with_failing_install(self, name="toy"):
        d = os.path.join(self.tmp, "toyfeatures", name)
        os.makedirs(os.path.join(d, "repo"))
        with open(os.path.join(d, "repo", "calc.py"), "w", encoding="utf-8") as f:
            f.write("def double(x):\n    raise NotImplementedError\n")
        for sub, text in (("reference/calc.py", "def double(x):\n    return x * 2\n"),
                          ("hidden/hidden_check.py", "pass\n")):
            os.makedirs(os.path.dirname(os.path.join(d, sub)), exist_ok=True)
            with open(os.path.join(d, sub), "w", encoding="utf-8") as f:
                f.write(text)
        for i in range(15):
            os.makedirs(os.path.join(d, "mutants", f"{i:02d}-m"))
            with open(os.path.join(d, "mutants", f"{i:02d}-m", "calc.py"), "w", encoding="utf-8") as f:
                f.write(f"def double(x):\n    return x + {i}\n")
        py = sys.executable
        data = {"request": "Add double(x).", "repo": "repo", "estimate_usd": {"vanilla": 0.1, "sdlc": 0.5},
                "impl": ["**/*.py"], "tests": ["hidden_check.py"], "test_command": [py, "-c", "pass"],
                "reference": "reference", "mutants": "mutants",
                "hidden": {"files": {"hidden_check.py": "hidden/hidden_check.py"}, "command": [py, "-c", "pass"],
                           "report": "exit"},
                "install": [py, "-c", "import sys; sys.stdout.buffer.write('✓ passed × failed ❯'"
                            ".encode('utf-8')); sys.exit(3)"]}
        with open(os.path.join(d, "feature.json"), "w", encoding="utf-8") as f:
            json.dump(data, f)
        return os.path.dirname(d)

    def test_check_features_prints_vitest_symbols_through_a_cp1252_pipe(self):
        d = self.toy_with_failing_install()
        p = self.bench("check-features", "--features-dir", d)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        self.assertIn("✓ passed × failed ❯", p.stdout)

    def test_run_prints_a_non_ascii_run_area(self):
        out = os.path.join(self.tmp, "Đồ án")
        p = self.bench("run", *self.common(), "--out", out, "--claude", self.fake, "--yes", "--runs", "1",
                       "--features", "alpha", "--jobs", "1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("Đồ án", p.stdout)
        self.assertNotIn("Traceback", p.stderr)

    def test_a_non_ascii_error_reaches_stderr_as_a_bench_line(self):
        p = self.bench("report", "--out", os.path.join(self.tmp, "không có"))
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertTrue(p.stderr.startswith("bench: "), p.stderr)
        self.assertIn("không có", p.stderr)
        self.assertNotIn("Traceback", p.stderr)


class SpawnTest(BenchCase):
    """M3: one resolve() for every child process, and nothing spawns or pools outside bench/procs.py."""

    def test_nothing_spawns_or_pools_outside_procs(self):
        pattern = re.compile(r"subprocess\.(run|Popen|call|check_output|check_call)\(|os\.system\(|os\.popen\(|"
                             r"ThreadPoolExecutor\(")
        offenders = []
        for path in sorted(glob.glob(os.path.join(PLUGIN_ROOT, "bench", "*.py"))):
            if os.path.basename(path) == "procs.py":
                continue
            with open(path, encoding="utf-8") as f:
                for n, line in enumerate(f, 1):
                    if pattern.search(line):
                        offenders.append(f"{os.path.basename(path)}:{n}: {line.strip()}")
        self.assertEqual(offenders, [])

    def fake_which(self, mapping):
        real = procs.shutil.which
        return mock.patch.object(procs.shutil, "which", lambda name, *a, **k: mapping.get(name) or real(name, *a, **k))

    def test_every_spawn_site_resolves_its_program(self):
        mapping = {"fakepnpm": sys.executable}
        script = os.path.join(self.tmp, "myclaude")
        with open(script, "w", encoding="utf-8") as f:
            f.write(f"#!{sys.executable}\n{FAKE_CLAUDE}")
        os.chmod(script, os.stat(script).st_mode | stat.S_IXUSR)
        if os.name == "posix":
            mapping["myclaude"] = script
        env = {"FAKE_LOG": self.log, "FAKE_MODE": "question", "CLAUDE_CONFIG_DIR": self.config_dir}
        with self.fake_which(mapping), mock.patch.dict(os.environ, env):
            self.assertEqual(mutation.run_cmd(["fakepnpm", "-c", "pass"], self.tmp, 30), (0, False))
            self.assertEqual(check_features._exec(["fakepnpm", "-c", "print('hi')"], self.tmp)[0], 0)
            self.assertEqual(procs.run(["fakepnpm", "-c", "pass"], cwd=self.tmp).returncode, 0)
            if os.name == "posix":
                run_dir = os.path.join(self.tmp, "rundir")
                os.makedirs(run_dir)
                result, code, timed_out, _ = runner.call_claude("myclaude", self.tmp, "hello", None, "m", 30, run_dir)
                self.assertEqual((code, timed_out), (0, False))
                self.assertEqual(result["result"], "Which option do you want?")  # the resolved script ran
                winner, _, _, error = judge.ask("myclaude", "m", "pick", self.tmp, 30)
                self.assertIsNone(winner)  # the fake answers with no verdict, but it started
                self.assertNotIn("could not start", error)

    def test_a_missing_program_is_a_message_not_a_traceback(self):
        with self.assertRaises(mutation.ScoreError):
            mutation.run_cmd(["no-such-program-xyz"], self.tmp, 5)
        self.assertEqual(check_features._exec(["no-such-program-xyz"], self.tmp)[0], 127)


if __name__ == "__main__":
    unittest.main()
