"""A prompt the harness writes (a background task's notice) is not the user's reply: it lifts no review cap and
accepts no trust-anchor notice. Claude Code fires UserPromptSubmit for it with a prompt starting `<task-notification>`
(seen headless on 2.1.354, 2026-12-22: a review cap unlocked with no reply from the user)."""
import json
import os

from helpers import HOOKS, ProjectTestCase, decision, run_hook

ROUNDS = ["python3", os.path.join(HOOKS, "review_rounds.py")]
ANCHOR = ["python3", os.path.join(HOOKS, "trust_anchor.py")]
NOTICE = ("<task-notification>\n<task-id>b1</task-id>\n<status>completed</status>\n"
          "<summary>Background command finished</summary>\n</task-notification>")
STATE = "# login\nStatus: active\nProcess: 3\nTrack: M\nRisk: {risk}\nCurrent: Stage 3 – Review\n"


class HarnessPromptTest(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.write(".sdlc/state/login.md", STATE.format(risk="high"))
        self.write(".sdlc/config.json", '{"commands": {"test": "npm test"}}')

    def prompt(self, hook, text):
        return run_hook(hook, {"hook_event_name": "UserPromptSubmit", "cwd": self.root, "prompt": text}, self.root)[1]

    def edit(self):
        return decision(ROUNDS, "Edit", {"file_path": self.path("src/login.ts")}, self.root)

    def test_a_task_notice_grants_no_review_round(self):
        self.write(".sdlc/.work/findings/login/code-reviewer-r2.md", "# r2\n\nVERDICT: FAIL — 1 high: H1\n")
        self.assertEqual(self.edit(), "deny")
        self.prompt(ROUNDS, NOTICE)
        self.prompt(ROUNDS, "\n  " + NOTICE)
        self.assertEqual(self.edit(), "deny")  # the cap still holds
        self.prompt(ROUNDS, "one more round")
        self.assertIsNone(self.edit())  # the user's own reply lifts it

    def stop(self):
        return run_hook(ANCHOR, {"hook_event_name": "Stop", "cwd": self.root}, self.root)[1]

    def notices(self):
        with open(self.path(".sdlc/.work/trust-anchor.json"), encoding="utf-8") as f:
            return json.load(f)["login"]["notices"]

    def test_a_task_notice_accepts_no_trust_anchor_notice(self):
        self.stop()
        self.write(".sdlc/state/login.md", STATE.format(risk="low"))
        self.assertIn("Risk: high → low", self.stop()["systemMessage"])
        self.assertIsNone(self.prompt(ANCHOR, NOTICE))  # not the prompt that tells the agent
        self.assertIsNone(self.prompt(ANCHOR, NOTICE))  # nor one that accepts
        self.assertTrue(self.notices())
        told = self.prompt(ANCHOR, "go")  # the user's prompt carries the notice to the agent
        self.assertIn("Risk: high → low", told["hookSpecificOutput"]["additionalContext"])
        self.assertTrue(self.notices())
