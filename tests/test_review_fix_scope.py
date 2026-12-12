"""A review fix that changes behaviour stays inside the request (BENCH-01): the rule is in every place a
finding is rated, so the built-in code-review path (rated by the orchestrator) and the plugin's reviewer agree."""
import os
import unittest

from helpers import PLUGIN_ROOT

RATING_PLACES = (
    "skills/orchestrator/references/review-brief.md",
    "agents/code-reviewer.md",
    "skills/orchestrator/references/flow-review.md",
    "skills/orchestrator/references/s-track.md",
)


def text(rel):
    with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
        return f.read()


class ReviewFixScopeTest(unittest.TestCase):
    def test_every_rating_place_makes_a_behaviour_change_past_the_request_a_ticket(self):
        for rel in RATING_PLACES:
            body = text(rel)
            # the rule itself
            self.assertIn("an input the request's own words accept", body, rel)
            self.assertIn("a decision, not a bug", body, rel)
            # what keeps real bugs in: a wrong result, a crash or an unsafe accept for a caller following the request
            self.assertIn("unsafe accept", body, rel)
            # an AC stretched to every input is never a high
            self.assertIn("for all inputs", body, rel)
            # test-only fixes are always made
            self.assertIn("only adds or tightens a test", body, rel)

    def test_spec_and_adr_record_the_rule(self):
        self.assertIn("an input the request's own words accept", text("docs/specs/03-scope-and-review.md"))
        self.assertIn("an input the request's own words accept", text("docs/adr/0023-two-review-rounds.md"))


if __name__ == "__main__":
    unittest.main()
