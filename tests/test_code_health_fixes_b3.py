"""Code-health fixes B3 (CH-2, CH-3, CH-9, CH-21): hot paths that grew with every finished feature or rule."""
import builtins
import io
import os
import subprocess
import sys
import tempfile
from unittest import mock

from helpers import PLUGIN_ROOT, ProjectTestCase

sys.path.insert(0, os.path.join(PLUGIN_ROOT, "hooks"))
sys.path.insert(0, PLUGIN_ROOT)
import diffstate  # noqa: E402
import sdlc_layout  # noqa: E402
import sdlc_review_gate  # noqa: E402
from core import config_loader, rule_engine  # noqa: E402


def git(root, *args):
    return subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "-C", root, *args], check=True,
                          capture_output=True, encoding="utf-8", errors="replace").stdout.strip()


class HotPathTest(ProjectTestCase):
    def features(self, done):
        for i in range(done):
            self.write(f".sdlc/2026-01-{i:02d}-s-done-{i}/state.md",
                       f"# f{i}\nStatus: done\nProcess: 3\nCurrent: Stage 4 – Ship\n")
        self.write(".sdlc/2026-02-01-m-live/state.md",
                   "# live\nStatus: active\nProcess: 3\nCurrent: Stage 2 – Build\nBase: abc1234\n")

    def git_calls(self, done):
        root = tempfile.mkdtemp(prefix="sdlc-hot-")
        self.addCleanup(__import__("shutil").rmtree, root, ignore_errors=True)
        self.root, saved = root, self.root
        try:
            git(root, "init", "-q")
            self.features(done)
            git(root, "add", "-A")
            git(root, "commit", "-q", "-m", "features")
            self.write(".sdlc/2026-02-01-m-live/state.md",
                       "# live\nStatus: done\nProcess: 3\nCurrent: Stage 4 – Ship\nBase: abc1234\n")
            self.write("app.py", "x = 1\n")
            git(root, "add", "-A")
            git(root, "commit", "-q", "-m", "ship")
            sha = git(root, "rev-parse", "HEAD")
            real = subprocess.run
            calls = []

            def counting(cmd, *a, **kw):
                if cmd and cmd[0] == "git":
                    calls.append(cmd)
                return real(cmd, *a, **kw)
            import gitq
            with mock.patch.object(gitq.subprocess, "run", counting):
                found = sdlc_review_gate._active_features(root, [sha])
                sdlc_review_gate.decide(root, [sha], set())
            return len(calls), found
        finally:
            self.root = saved

    def test_commit_review_git_calls_dont_grow_with_features(self):
        few, found = self.git_calls(3)
        many, found_many = self.git_calls(50)
        self.assertEqual(len(found), 1)  # the commit that finished the live feature is still found
        self.assertEqual(len(found_many), 1)
        self.assertEqual(few, many)

    def test_active_reads_only_headers_of_other_features(self):
        body = "x" * 200_000 + "\n"
        for i in range(20):
            self.write(f".sdlc/2026-01-{i:02d}-s-done/state.md", f"# f{i}\nStatus: done\nProcess: 3\n{body}")
        self.write(".sdlc/2026-02-01-m-live/state.md", "# live\nStatus: active\nProcess: 3\nCurrent: Stage 2\n" + body)
        read = []
        real_open = builtins.open

        class Counting(io.TextIOWrapper):
            pass

        def counting_open(path, *a, **kw):
            fh = real_open(path, *a, **kw)
            if str(path).endswith("state.md"):
                orig = fh.read

                def read_some(n=-1):
                    out = orig(n)
                    read.append(len(out))
                    return out
                fh.read = read_some
            return fh
        with mock.patch.object(builtins, "open", counting_open):
            active = list(sdlc_layout.active(self.root))
        self.assertEqual([n for n, _ in active], ["2026-02-01-m-live"])
        self.assertTrue(active[0][1].endswith(body))  # the active feature's text in full
        self.assertLessEqual(sum(read) - len(active[0][1]), 20 * 4096)

    def test_clean_tree_baseline_runs_rev_parse_once(self):
        git(self.root, "init", "-q")
        self.write("a.py", "x = 1\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "one")
        real = subprocess.run
        rev_parses = []

        def counting(cmd, *a, **kw):
            if "rev-parse" in cmd and cmd[-1] == "HEAD":
                rev_parses.append(cmd)
            return real(cmd, *a, **kw)
        import gitq
        with mock.patch.object(gitq.subprocess, "run", counting):  # every hook runs git through gitq (B6)
            sha = diffstate.capture_git_baseline(self.root)
        self.assertEqual(sha, git(self.root, "rev-parse", "HEAD"))
        self.assertEqual(len(rev_parses), 1)

    def test_transcript_is_read_once_per_run(self):
        transcript = self.write("t.jsonl", '{"msg": "done here"}\n')
        rules = []
        for i in range(3):
            path = self.write(f".claude/hookify.r{i}.local.md",
                              f"---\nname: r{i}\nenabled: true\nevent: stop\naction: warn\nconditions:\n"
                              f"  - field: transcript\n    operator: contains\n    pattern: nope{i}\n---\nmsg {i}\n")
            rules.append(config_loader.load_rule_file(path))
        opened = []
        real_open = builtins.open

        def counting_open(path, *a, **kw):
            if str(path) == transcript:
                opened.append(path)
            return real_open(path, *a, **kw)
        with mock.patch.object(builtins, "open", counting_open):
            rule_engine.RuleEngine().evaluate_rules([r for r in rules if r], {
                "hook_event_name": "Stop", "transcript_path": transcript})
        self.assertEqual(len(opened), 1)
