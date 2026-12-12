"""A fix made after the last review is small enough that its test and verify.py can stand for a reviewer; a fix
that adds mechanism is a ticket or a decision, and a structural fix is decided before it is built."""
import os
import unittest

from helpers import PLUGIN_ROOT

ROUND_TWO_PLACES = (
    "skills/orchestrator/references/flow-review.md",
    "skills/orchestrator/references/review-brief.md",
    "skills/orchestrator/references/s-track.md",
)


def text(rel):
    with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
        return f.read()


class LateRoundFixesTest(unittest.TestCase):
    def test_from_round_two_only_a_local_fix_runs_without_a_review(self):
        for rel in ROUND_TWO_PLACES:
            body = text(rel)
            # what may still be fixed without another round
            self.assertIn("inside the lines the change already touches", body, rel)
            # what may not: new mechanism goes to a ticket
            self.assertIn("adds mechanism", body, rel)
            # an unconfirmed finding is never fixed after the last review
            self.assertIn("unconfirmed", body, rel)

    def test_a_late_high_that_needs_new_mechanism_goes_to_the_user(self):
        for rel in ("skills/orchestrator/references/flow-review.md", "skills/orchestrator/references/s-track.md"):
            self.assertIn("a high whose fix adds mechanism", text(rel), rel)

    def test_a_structural_fix_is_decided_first(self):
        self.assertIn("A structural fix larger than the change it fixes",
                      text("skills/orchestrator/references/flow-review.md"))

    def test_spec_and_adr_record_it(self):
        self.assertIn("inside the lines the change already touches", text("docs/specs/03-scope-and-review.md"))
        self.assertIn("inside the lines the change already touches", text("docs/adr/0023-two-review-rounds.md"))


if __name__ == "__main__":
    unittest.main()
