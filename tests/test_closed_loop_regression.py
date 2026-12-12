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


class ShipUnchanged(ProjectTestCase):
    def test_ship_with_no_queue_row_adds_no_output_or_file(self):
        from test_ship import ready_feature
        ready_feature(self)
        p = subprocess.run([sys.executable, os.path.join(PLUGIN_ROOT, "scripts", "ship.py"), "--root", self.root,
                            "login", "--review", "No review ran.", "--json"], capture_output=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        out = json.loads(p.stdout)
        self.assertNotIn("queue", out)
        self.assertFalse(os.path.exists(self.path(".sdlc/queue.md")))
        self.assertNotIn(".sdlc/queue.md", out["staged"])

    def test_ship_with_a_queue_but_no_row_for_the_feature_leaves_it_alone(self):
        from test_ship import ready_feature
        ready_feature(self)
        subprocess.run([sys.executable, INTAKE, "--root", self.root, "add", "--request", "x", "--source", "gh-2",
                        "--size", "S", "--priority", "low"], capture_output=True)
        before = self.read(".sdlc/queue.md")
        p = subprocess.run([sys.executable, os.path.join(PLUGIN_ROOT, "scripts", "ship.py"), "--root", self.root,
                            "login", "--review", "No review ran.", "--json"], capture_output=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertNotIn("queue", json.loads(p.stdout))
        self.assertEqual(self.read(".sdlc/queue.md"), before)


class AutopilotFeatureUnchanged(ProjectTestCase):
    def test_autopilot_feature_runs_a_backlog_as_before(self):
        from test_autopilot import BACKLOG, STUB  # its fixture: a backlog of two slices and a stub claude
        state = self.write(".sdlc/state/login.md", "# login\nStatus: active\nProcess: 3\nCurrent: Stage 3 – Review\n")
        backlog = self.write("docs/sdlc/intents/login/backlog.md", BACKLOG)
        stub = self.write("bin/stub.py", STUB)
        if os.name == "nt":
            self.write("bin/claude.cmd", f'@"{sys.executable}" "{stub}" %*\n')
        else:
            self.write("bin/claude", f'#!/bin/sh\nexec "{sys.executable}" "{stub}" "$@"\n')
            os.chmod(self.path("bin/claude"), 0o755)
        env = dict(os.environ, PATH=self.path("bin") + os.pathsep + os.environ["PATH"], STUB_LOG=self.path("calls.log"),
                   STUB_MODE="done", STUB_BACKLOG=backlog, STUB_STATE=state)
        script = os.path.join(PLUGIN_ROOT, "scripts", "autopilot.py")
        p = subprocess.run([sys.executable, script, "--root", self.root, "login"], capture_output=True,
                           encoding="utf-8", env=env)
        self.assertEqual(self.read("calls.log").splitlines(),
                         ["/sdlc:start B1 --autopilot", "/sdlc:start B2 --autopilot", "/sdlc:start --autopilot"])
        self.assertEqual((p.returncode, json.loads(p.stdout)),
                         (0, {"stopped": "feature close ran: the branch is kept; say merge or PR to go further",
                              "ran": ["B1", "B2", "feature close"]}))
        p = subprocess.run([sys.executable, script, "--root", self.root], capture_output=True, encoding="utf-8")
        self.assertEqual((p.returncode, json.loads(p.stdout)),
                         (2, {"stopped": "usage: the following arguments are required: feature", "ran": []}))


class StartRequestUnchanged(unittest.TestCase):
    """A request that isn't `Q-<n>` parses as before: the sentences that say how stay word for word."""

    def test_plain_requests_parse_as_before(self):
        with open(os.path.join(PLUGIN_ROOT, "commands", "start.md"), encoding="utf-8") as f:
            start = f.read()
        for sentence in (
                "If the request is empty, resume the active feature in `.sdlc/` (on a backlog, its current or next "
                "ready slice), or ask what to build if there is none.",
                "A request that is `B<n>` runs that slice of the active feature's backlog.",
                "A trailing `--autopilot` means `scripts/autopilot.py` started this headless session: follow the "
                "orchestrator's autopilot rules (Backlog slices), and ignore the flag when deciding whether the request "
                "is empty or `B<n>` (`--autopilot` alone resumes the active feature; every slice done: Feature close).",
                "Never start `scripts/autopilot.py` yourself, or ask whether to."):
            with self.subTest(sentence=sentence[:40]):
                self.assertIn(sentence, start)


if __name__ == "__main__":
    unittest.main()
