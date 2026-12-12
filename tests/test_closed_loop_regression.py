"""Spec 14, the owner's constraint: with no queue and no control app the plugin behaves exactly as before. Regression
tests, not acceptance tests: each passes on main by design, and must keep passing with the closed loop in place."""
import json
import os
import subprocess
import sys
import unittest

from helpers import HOOKS, PLUGIN_ROOT, ProjectTestCase, ask_user_question, run_hook

sys.path.insert(0, HOOKS)
STATE_PY = os.path.join(PLUGIN_ROOT, "scripts", "state.py")
INTAKE = os.path.join(PLUGIN_ROOT, "scripts", "intake.py")
HOOK = [sys.executable, os.path.join(HOOKS, "plan_approval.py")]
UTF8 = {"PYTHONUTF8": "1"}


class PlanApprovalUnchanged(ProjectTestCase):
    config = ProjectTestCase.write_config

    def run_py(self, script, *args):
        p = subprocess.run([sys.executable, script, "--root", self.root, *args], capture_output=True,
                           encoding="utf-8", errors="replace")
        return p.returncode, p.stdout + p.stderr

    def new(self, name):
        code, out = self.run_py(STATE_PY, "new", name, "--track", "M", "--risk", "low", "--footprint", "1",
                                "--task", "Build it | AC-001 | a.py")
        self.assertEqual(code, 0, out)

    def prompt(self, text):
        run_hook(HOOK, {"hook_event_name": "UserPromptSubmit", "cwd": self.root, "prompt": text}, self.root, UTF8)

    def store(self):
        path = self.path(".sdlc/.work/approvals.json")
        return self.read_json(".sdlc/.work/approvals.json") if os.path.exists(path) else {}

    def test_typed_and_dialog_plan_approval_work_with_no_queue(self):
        self.config(approval="ml")
        self.new("login")
        self.prompt("approve login")
        self.assertEqual(self.store()["login"]["by"], "typed")
        self.prompt("ok, go on")  # another prompt takes a waiting feature's approval back, as before
        self.assertEqual(self.store(), {})
        ask_user_question(self.root, "plan_approval.py", [("Approve the plan for login?", "Approve")], "Approve plan",
                          ["Approve", "Change something"], "toolu_1")
        self.assertEqual(self.store()["login"]["by"], "dialog")
        self.assertFalse(os.path.exists(self.path(".sdlc/queue.md")))  # nothing writes a queue unasked
        code, out = self.run_py(STATE_PY, "advance", "login", "2", "--gate", "pass")
        self.assertEqual(code, 0, out)

    def test_a_queue_key_never_shadows_a_features_key(self):
        self.config(approval="ml")
        os.makedirs(self.path(".sdlc"), exist_ok=True)
        subprocess.run([sys.executable, INTAKE, "--root", self.root, "add", "--request", "x", "--source", "gh-2",
                        "--size", "S", "--priority", "low"], capture_output=True)
        self.new("q-001")  # a feature whose lower-case name looks like a queue id
        self.prompt("approve Q-001")  # the queue row, upper case
        self.assertEqual(sorted(self.store()), ["Q-001"])
        code, out = self.run_py(STATE_PY, "advance", "q-001", "2", "--gate", "pass")
        self.assertNotEqual(code, 0, out)  # the queue approval isn't the feature's
        self.prompt("approve q-001")  # the feature, as before
        self.assertEqual(self.store()["q-001"]["by"], "typed")
        self.assertEqual(self.run_py(STATE_PY, "advance", "q-001", "2", "--gate", "pass")[0], 0)
        self.assertIn("Q-001", self.store())  # leaving Define spent only the feature's approval


if __name__ == "__main__":
    unittest.main()
