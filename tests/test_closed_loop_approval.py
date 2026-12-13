"""Spec 14 B2: a queue item is approved only by the owner's own act, recorded by plan_approval.py under `Q-<n>`;
`intake.py next` and `set … approved` read that store, never the queue's text."""
import json
import os
import subprocess
import sys
import unittest

from helpers import HOOKS, PLUGIN_ROOT, ProjectTestCase, ask_user_question, run_hook

INTAKE = os.path.join(PLUGIN_ROOT, "scripts", "intake.py")
HOOK = [sys.executable, os.path.join(HOOKS, "plan_approval.py")]
STORE = ".sdlc/.work/approvals.json"


class QueueCase(ProjectTestCase):
    def setUp(self):
        super().setUp()
        os.makedirs(self.path(".sdlc"))
        for request, source, priority in (("Fix export", "gh-1", "normal"), ("Add filter", "gh-2", "high"),
                                          ("Tidy docs", "gh-3", "high"), ("Old cleanup", "gh-4", "low")):
            self.intake("add", "--request", request, "--source", source, "--size", "S", "--priority", priority)

    def intake(self, *args):
        p = subprocess.run([sys.executable, INTAKE, "--root", self.root, *args], capture_output=True, encoding="utf-8")
        return p.returncode, json.loads(p.stdout)

    def store(self):
        return self.read_json(STORE) if os.path.exists(self.path(STORE)) else {}

    def ask(self, pairs, use_id, record=True, header="Approve item"):
        ask_user_question(self.root, "plan_approval.py", pairs, header, ["Approve", "Leave it"], use_id, record=record)

    def prompt(self, text):
        run_hook(HOOK, {"hook_event_name": "UserPromptSubmit", "cwd": self.root, "prompt": text}, self.root,
                 {"PYTHONUTF8": "1"})


class QueueApprovalTest(QueueCase):
    def test_only_the_owners_answer_approves_a_queue_item(self):
        # one call, several questions with the same header: each answer read by its own question text
        self.ask([("Approve queue item Q-001 (Fix export)?", "Leave it"),
                  ("Approve queue item Q-002 (Add filter)?", "Approve (Recommended)")], "toolu_1")
        self.assertEqual(sorted(self.store()), ["Q-002"])
        self.assertEqual(self.store()["Q-002"]["by"], "dialog")
        self.ask([("Approve queue item Q-002 (Add filter)?", "Leave it")], "toolu_2")  # taken back
        self.assertEqual(self.store(), {})
        self.ask([("Approve queue item Q-003?", "Approve")], "toolu_3", record=False)  # not seen by user_answer.py
        self.ask([("Approve queue item Q-003?", "Approve with changes")], "toolu_4")  # not the option
        self.ask([("Approve queue item Q-003?", "Approve")], "toolu_5", header="Approve plan")  # another gate
        self.ask([("Approve Q-001 and Q-003?", "Approve")], "toolu_6")  # names two rows
        self.ask([("Approve queue item Q-099?", "Approve")], "toolu_7")  # no such row
        self.assertEqual(self.store(), {})
        self.prompt("approve Q-003")
        self.assertEqual(self.store()["Q-003"]["by"], "typed")
        self.prompt("ok, carry on")  # another prompt takes nothing back
        self.prompt("approve Q-3 please")
        self.assertEqual(sorted(self.store()), ["Q-003"])

    def test_next_and_set_approved_read_the_store(self):
        self.assertEqual(self.intake("next"), (0, {"next": None}))
        code, out = self.intake("set", "Q-002", "approved")
        self.assertEqual(code, 1, out)  # no owner's approval in the store
        self.assertIn("Approve item", out["error"])
        self.prompt("approve Q-002")
        self.prompt("approve Q-003")
        self.prompt("approve Q-001")
        for qid in ("Q-001", "Q-002", "Q-003"):
            self.assertEqual(self.intake("set", qid, "approved")[0], 0)
        # a row marked approved by hand, with no key, never runs
        text = self.read(".sdlc/queue.md").replace("| low | new |", "| low | approved |")
        self.write(".sdlc/queue.md", text)
        self.assertEqual(self.intake("next")[1]["next"]["id"], "Q-002")  # high, oldest first
        self.intake("set", "Q-002", "started: 2026-12-12-m-q2-add-filter")
        self.assertEqual(self.intake("next")[1]["next"]["id"], "Q-003")
        self.intake("set", "Q-003", "dropped: not needed")
        self.assertEqual(self.intake("next")[1]["next"]["id"], "Q-001")
        self.intake("set", "Q-001", "new")
        self.assertEqual(self.intake("next"), (0, {"next": None}))  # Q-004 is approved only in the text


if __name__ == "__main__":
    unittest.main()
