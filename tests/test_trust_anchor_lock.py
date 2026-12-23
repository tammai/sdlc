"""hooks/trust_anchor.py: the state file's `## Test lock` may only grow (2026-12-20-m-test-lock-anchor)."""
import json
import os
import subprocess
import unittest

from helpers import ProjectTestCase, anchor_asks, anchor_reply, run_hook
from test_trust_anchor import HOOK, STATE  # names only: binding the test class here would run it twice

A, B = "a" * 64, "b" * 64


class LockAnchorTest(ProjectTestCase):
    def setUp(self):
        super().setUp()
        git = ["git", "-C", self.root, "-c", "user.email=t@t", "-c", "user.name=t"]
        self.write(".gitignore", ".sdlc/.work/\n")
        self.write("src/login.ts", "export const a = 1\n")
        subprocess.run(git + ["init", "-q"], check=True)
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["commit", "-q", "-m", "init"], check=True)
        self.base = subprocess.run(git + ["rev-parse", "--short", "HEAD"], capture_output=True,
                                   encoding="utf-8").stdout.strip()

    def state(self, lines, heading="## Test lock"):
        body = "".join(f"- `{f}` sha256:{sha}\n" for f, sha in lines)
        self.write(".sdlc/login/state.md", STATE.format(track="M", risk="low", base=self.base, stage=2)
                   + f"\n{heading}\n{body}\n## Gate log\n-\n")

    def stop(self, env=None, active=False):
        code, out, _, err = run_hook(HOOK, {"hook_event_name": "Stop", "cwd": self.root, "stop_hook_active": active},
                                     self.root, env)
        self.assertEqual(code, 0, err)
        return out

    def assertNotice(self, out, *words):
        self.assertTrue(out and anchor_asks(out), out)
        for w in words:
            self.assertIn(w, out["systemMessage"])

    def test_a_removed_lock_line_is_a_notice(self):
        self.state([("tests/test_a.py", A), ("tests/test_b.py", B)])
        self.assertIsNone(self.stop())
        self.state([("tests/test_a.py", A)])
        self.assertNotice(self.stop(), "Test lock", "tests/test_b.py")
        # headless autopilot: no one sees it, so it blocks once and the agent records it
        anchor_reply(self.root)
        self.assertIsNone(self.stop())
        self.state([])
        out = self.stop({"SDLC_AUTOPILOT": "1"})
        self.assertEqual(out["decision"], "block", out)
        self.assertIn("tests/test_a.py", out["reason"])
        self.assertIsNone(self.stop({"SDLC_AUTOPILOT": "1"}, active=True))

    def test_a_changed_hash_is_a_notice(self):
        self.state([("tests/test_a.py", A)])
        self.assertIsNone(self.stop())
        self.state([("tests/test_a.py", B)])
        self.assertNotice(self.stop(), "Test lock", "tests/test_a.py")

    def test_a_project_state_module_on_the_python_path_does_not_silence_it(self):
        # 2026-12-22 benchmark judges (REV-19): a project `state.py` on PYTHONPATH was imported for the plugin's
        self.write("lib/state.py", "VALUE = 1\n")
        env = {"PYTHONPATH": self.path("lib")}
        self.state([("tests/test_a.py", A)])
        self.assertIsNone(self.stop(env))
        self.state([])
        self.assertNotice(self.stop(env), "Test lock", "tests/test_a.py")

    def test_a_second_copy_of_the_state_file_does_not_hide_a_removed_line(self):
        # REV-19: with a copy at .sdlc/state/<f>.md the hook read the copy, and verify.py the real one
        self.state([("tests/test_a.py", A)])
        self.assertIsNone(self.stop())
        with open(self.path(".sdlc/login/state.md"), encoding="utf-8") as f:
            self.write(".sdlc/state/login.md", f.read())
        self.state([])
        self.assertNotice(self.stop(), "Test lock", "tests/test_a.py")

    def test_a_state_file_with_a_bad_byte_is_still_read(self):
        # REV-19: one byte that isn't UTF-8 ended the hook without a word
        self.state([("tests/test_a.py", A)])
        self.assertIsNone(self.stop())
        self.state([])
        with open(self.path(".sdlc/login/state.md"), "ab") as f:
            f.write(b"\xff\n")
        self.assertNotice(self.stop(), "Test lock", "tests/test_a.py")

    def test_a_record_with_a_wrong_shaped_entry_is_reset_not_obeyed(self):
        # benchmark judge, 2026-12-22: `notices: 5` or `fields: 5` in the record ended the hook without a word
        for key in ("notices", "fields"):
            with self.subTest(key=key):
                self.state([("tests/test_a.py", A)])
                self.stop()
                anchor_reply(self.root)
                path = self.path(".sdlc/.work/trust-anchor.json")
                with open(path, encoding="utf-8") as f:
                    record = json.load(f)
                record["login"][key] = 5
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(record, f)
                out = self.stop()
                self.assertTrue(out and anchor_asks(out), out)
                self.assertIn("damaged", out["systemMessage"])
                anchor_reply(self.root)

    def test_an_added_line_is_silent_and_its_removal_shows(self):
        self.state([("tests/test_a.py", A)])
        self.assertIsNone(self.stop())
        self.state([("tests/test_a.py", A), ("tests/test_b.py", B)])  # the red step for a later AC
        self.assertIsNone(self.stop())
        self.state([("tests/test_a.py", A)])
        self.assertNotice(self.stop(), "tests/test_b.py")

    def test_the_users_reply_accepts_the_lock_as_shown(self):
        self.state([("tests/test_a.py", A), ("tests/test_b.py", B)])
        self.stop()
        self.state([("tests/test_a.py", A)])
        self.assertNotice(self.stop(), "tests/test_b.py")
        anchor_reply(self.root)
        self.assertIsNone(self.stop())
        self.state([("tests/test_a.py", A), ("tests/test_c.py", B)])  # still only grows from what was accepted
        self.assertIsNone(self.stop())

    def test_an_older_anchor_takes_the_lock_as_first_seen(self):
        self.state([("tests/test_a.py", A), ("tests/test_b.py", B)])
        self.stop()
        path = self.path(".sdlc/.work/trust-anchor.json")
        with open(path, encoding="utf-8") as f:
            record = json.load(f)
        self.assertTrue(any(k.startswith("lock") for k in record["login"]), record)
        for key in [k for k in record["login"] if k.startswith("lock")]:
            del record["login"][key]  # as a record written before this release
        with open(path, "w", encoding="utf-8") as f:
            json.dump(record, f)
        self.state([("tests/test_a.py", A)])
        self.assertIsNone(self.stop())
        self.state([])  # watched from then on
        self.assertNotice(self.stop(), "tests/test_a.py")

    def test_a_lock_verify_cannot_read_counts_as_removed(self):
        self.state([("tests/test_a.py", A)])
        self.assertIsNone(self.stop())
        self.state([("tests/test_a.py", A)], heading="## Test Lock")
        self.assertNotice(self.stop(), "tests/test_a.py")


if __name__ == "__main__":
    unittest.main()
