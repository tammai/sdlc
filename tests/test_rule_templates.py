"""The test and code-style rules projects get carry the practices that separated the best attempts in the
2026-12-11 audit (BENCH-02)."""
import os
import unittest

from helpers import PLUGIN_ROOT


def rule(name):
    with open(os.path.join(PLUGIN_ROOT, "templates", "project", "rules", name), encoding="utf-8") as f:
        return f.read()


class TestRulesTemplateTest(unittest.TestCase):
    def test_tests_rule_asks_for_known_answers_boundaries_and_the_wrong_implementation_killed(self):
        text = rule("tests.md")
        for phrase in (
            "known-answer value",            # an expected value not computed by the code under test
            "first and last",                # each input class at its boundaries
            "wrong implementation",          # which plausible mistake the test kills
            "nearest valid input",           # a new rejection keeps the valid neighbour accepted
            "no output shows",               # the one exception to mocking only at boundaries
            "round or finding ids",          # no review history in test names
        ):
            self.assertIn(phrase, text)
        # a minimum, not padding: the other values may be derived
        self.assertIn("may be derived", text)

    def test_code_style_names_unreachable_error_handling(self):
        self.assertIn("unreachable", rule("code-style.md"))


if __name__ == "__main__":
    unittest.main()
