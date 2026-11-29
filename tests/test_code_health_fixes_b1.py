"""Code-health fixes B1 (CH-1): the agentic security review builds its prompts through review_api, so the project's
security guidance reaches the reviewer and the refute stage, anchoring and formatter exist once."""
import asyncio
import os
import sys
import types
import unittest
from unittest import mock

from helpers import PLUGIN_ROOT

sys.path.insert(0, os.path.join(PLUGIN_ROOT, "hooks"))
import extensibility  # noqa: E402
import llm  # noqa: E402
import review_api  # noqa: E402

GUIDANCE = "\n\n<project-security-guidance>\nNever log tokens.\n</project-security-guidance>"
DIFF = [("app.py", "@@ -1 +1,2 @@\n x = 1\n+run(request.args['cmd'], shell=True)\n")]
CANDIDATE = {"filePath": "app.py", "category": "Command injection", "severity": "high",
             "vulnerableCode": "run(request.args['cmd'], shell=True)", "fix": "use a list"}


class ReviewPromptTest(unittest.TestCase):
    def review(self):
        """Run _agentic_review with a fake SDK; return the (system, prompt) of each agent call."""
        calls = []
        replies = [({"findings": [dict(CANDIDATE)]}, 1, None), ({"survived": [0], "refuted": []}, 1, None)]

        def fake_run(coro):
            frame = coro.cr_frame.f_locals
            calls.append((frame["system"], frame["prompt"]))
            coro.close()
            return replies[min(len(calls), len(replies)) - 1]

        sdk = types.ModuleType("claude_agent_sdk")
        for name in ("AssistantMessage", "ClaudeAgentOptions", "ResultMessage", "query"):
            setattr(sdk, name, object)
        env = {k: v for k, v in os.environ.items() if not k.startswith("SG_")}
        env["SG_AGENTIC_ITER2"] = "0"
        with mock.patch.dict(sys.modules, {"claude_agent_sdk": sdk}), \
                mock.patch.object(asyncio, "run", fake_run), \
                mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(extensibility, "_guidance_block", GUIDANCE):
            guidance, vulns, metrics = llm._agentic_review("/repo", DIFF, ["app.py"], {})
        return calls, guidance, vulns

    def test_investigate_prompt_holds_the_guidance_block(self):
        calls, _, _ = self.review()
        investigate = calls[0][1]
        self.assertIn(GUIDANCE, investigate)
        with mock.patch.object(extensibility, "_guidance_block", GUIDANCE):
            self.assertEqual(investigate, review_api.build_investigate_prompt(["app.py"], DIFF))

    def test_refute_prompt_and_anchoring_are_review_apis(self):
        calls, guidance, vulns = self.review()
        system, prompt = calls[1]
        self.assertEqual(system, review_api.AGENTIC_REFUTE_SYSTEM)
        diff_text = "\n\n".join(f"=== DIFF: {fp} ===\n{c}" for fp, c in review_api.cap_diff_for_prompt(DIFF)[0])
        anchored = review_api.tag_diff_anchor([dict(CANDIDATE)], diff_text)
        self.assertEqual(prompt, review_api.build_refute_prompt(anchored, diff_text))
        self.assertEqual(vulns[0]["_diff_anchor"], "in_diff")
        self.assertEqual(guidance, review_api.format_findings(vulns))
        # the formatter puts critical before high before medium, as llm's did
        mixed = [dict(CANDIDATE, severity="medium"), dict(CANDIDATE, severity="critical", filePath="b.py")]
        self.assertTrue(llm._format_vulns_guidance(mixed).index("[CRITICAL]")
                        < llm._format_vulns_guidance(mixed).index("[MEDIUM]"))
        # the source holds no second copy of the refute prompt
        with open(os.path.join(PLUGIN_ROOT, "hooks", "llm.py"), encoding="utf-8") as f:
            self.assertNotIn("Now adversarially try to DISPROVE each one", f.read())
