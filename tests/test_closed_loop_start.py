"""Spec 14 B3: `/sdlc:start Q-<n>` starts only an approved row and spends its approval; Ship marks the row done."""
import json
import os
import subprocess
import sys
import unittest

from helpers import HOOKS, PLUGIN_ROOT, ProjectTestCase, run_hook
from test_ship import STATE

INTAKE = os.path.join(PLUGIN_ROOT, "scripts", "intake.py")
SHIP = os.path.join(PLUGIN_ROOT, "scripts", "ship.py")
HOOK = [sys.executable, os.path.join(HOOKS, "plan_approval.py")]
FEATURE = "2026-12-12-m-q2-add-filter"


class QueueStartTest(ProjectTestCase):
    def intake(self, *args):
        p = subprocess.run([sys.executable, INTAKE, "--root", self.root, *args], capture_output=True, encoding="utf-8")
        return p.returncode, json.loads(p.stdout)

    def queue(self):
        os.makedirs(self.path(".sdlc"), exist_ok=True)
        for request, source in (("Fix export", "todo:abc"), ("Add filter", "todo:def"), ("Month view", "gh-7")):
            self.intake("add", "--request", request, "--source", source, "--size", "M", "--priority", "normal")

    def approve(self, qid):
        run_hook(HOOK, {"hook_event_name": "UserPromptSubmit", "cwd": self.root, "prompt": f"approve {qid}"},
                 self.root, {"PYTHONUTF8": "1"})
        self.assertEqual(self.intake("set", qid, "approved")[0], 0)

    def row(self, qid):
        return next(ln for ln in self.read(".sdlc/queue.md").splitlines() if ln.startswith(f"| {qid} "))

    def test_start_needs_an_approved_row_and_spends_it(self):
        self.queue()
        code, out = self.intake("start", "Q-002", FEATURE)
        self.assertEqual(code, 1)
        self.assertIn("new", out["error"])  # names its status
        self.approve("Q-002")
        code, out = self.intake("start", "Q-002", "2026-12-12-m-q3-add-filter")
        self.assertEqual(code, 1, out)  # the name doesn't carry the row
        code, out = self.intake("start", "Q-002", FEATURE)
        self.assertEqual(code, 0, out)
        self.assertTrue(self.row("Q-002").endswith(f"| started: {FEATURE} |"))
        self.assertNotIn("Q-002", self.read_json(".sdlc/.work/approvals.json"))  # spent
        text = self.read(".sdlc/queue.md").replace(f"started: {FEATURE}", "approved")  # set back by hand
        self.write(".sdlc/queue.md", text)
        self.assertEqual(self.intake("start", "Q-002", FEATURE)[0], 1)  # no approval left to run on
        self.approve("Q-003")
        self.assertEqual(self.intake("start", "Q-003", "2026-12-12-m-gh-7-month-view")[0], 0)  # a GitHub source

    def test_ship_marks_the_row_done(self):
        self.queue()
        self.approve("Q-002")
        self.intake("start", "Q-002", FEATURE)
        self.git("init", "-q", "-b", "main")
        self.write(".gitignore", ".sdlc/.work/\n")
        self.write(".sdlc/config.json", json.dumps({"commands": {"test": "python3 -c \"print('ok')\""}}))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        base = self.git("rev-parse", "HEAD")
        self.write(f".sdlc/{FEATURE}/state.md", STATE.format(base=base).replace("login", FEATURE))
        self.write(f".sdlc/{FEATURE}/change.md", "# Change\n\n## Acceptance criteria\n\n## Acceptance tests\n\n"
                   "| AC | Test | Run |\n|---|---|---|\n")
        self.write("src/store.py", "x = 1\n")
        p = subprocess.run([sys.executable, SHIP, "--root", self.root, FEATURE, "--review", "No review ran."],
                           capture_output=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertTrue(self.row("Q-002").endswith(f"| done: {FEATURE} |"))
        self.assertTrue(self.row("Q-001").endswith("| new |"))


if __name__ == "__main__":
    unittest.main()
