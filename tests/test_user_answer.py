"""hooks/user_answer.py: an AskUserQuestion call counts as the user's reply only when the agent left `answers` empty."""
import os
import unittest

from helpers import HOOKS, ProjectTestCase, decision, run_hook

HOOK = ["python3", os.path.join(HOOKS, "user_answer.py")]
STATE = "# login\nStatus: active\nProcess: 3\nTrack: M\nRisk: low\nCurrent: Stage 3 – Review\n"
QUESTION = {"question": "Accept?", "header": "Trust anchor", "options": [{"label": "Accept"}, {"label": "Undo it"}]}


class UserAnswerTest(ProjectTestCase):
    def ask(self, **extra):
        return decision(HOOK, "AskUserQuestion", dict({"questions": [QUESTION]}, **extra), self.root,
                        tool_use_id="toolu_1")

    def test_a_call_with_answers_filled_in_is_denied_and_a_clean_one_recorded(self):
        self.write(".sdlc/state/login.md", STATE)
        self.assertEqual(self.ask(answers={"Accept?": "Accept"}), "deny")
        self.assertFalse(os.path.exists(self.path(".sdlc/.work/asked.json")))
        self.assertIsNone(self.ask())
        self.assertIn("toolu_1", self.read(".sdlc/.work/asked.json"))

    def test_with_no_active_feature_it_is_silent_and_writes_nothing(self):
        # Setup asks questions before it ignores .sdlc/.work/: a store written then would land in its commits
        self.write(".sdlc/config.json", "{}")
        self.assertIsNone(self.ask(answers={"Accept?": "Accept"}))
        self.assertFalse(os.path.exists(self.path(".sdlc/.work/asked.json")))

    def test_the_secrets_question_bundled_with_another_is_denied(self):
        # 3.30.3 smoke C10: setup asked the secrets store as a tab beside the PRD; denied with or without a feature
        self.write(".sdlc/config.json", "{}")
        secrets = {"question": "Where do the secrets live?", "header": "Secrets",
                   "options": [{"label": "none"}, {"label": "env-file"}]}
        prd = {"question": "Use this PRD?", "header": "PRD", "options": [{"label": "Yes"}, {"label": "No"}]}
        bundled = lambda: decision(HOOK, "AskUserQuestion", {"questions": [prd, secrets]}, self.root,  # noqa: E731
                                   tool_use_id="toolu_2")
        self.assertEqual(bundled(), "deny")
        self.assertIsNone(decision(HOOK, "AskUserQuestion", {"questions": [secrets]}, self.root, tool_use_id="t3"))
        self.assertIsNone(decision(HOOK, "AskUserQuestion", {"questions": [prd, QUESTION]}, self.root,
                                   tool_use_id="t4"))
        self.write(".sdlc/state/login.md", STATE)
        self.assertEqual(bundled(), "deny")


if __name__ == "__main__":
    unittest.main()
