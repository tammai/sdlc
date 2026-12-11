"""Issue #179, review round 1: the docs around the 2-to-3 range and Cut scope say what the plugin does."""
import os
import unittest

from helpers import PLUGIN_ROOT


def text(rel):
    with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
        return f.read()


def line(rel, start):
    return next(x for x in text(rel).splitlines() if x.startswith(start))


class ReviewConvergenceRoundOneTest(unittest.TestCase):
    # C1: the settings menu offers only values scaffold.py takes
    def test_the_settings_menu_offers_two_or_three(self):
        menu = line("commands/setup.md", "- Arguments are `settings`")
        self.assertNotIn("2, 3, 5", menu)
        self.assertIn("`review_rounds` 2 or 3", menu)

    # C2: a cut AC leaves the record too, so verify passes on the reduced change
    def test_cut_scope_moves_the_cut_criteria_out(self):
        for rel in ("skills/orchestrator/references/flow-review.md", "skills/orchestrator/references/s-track.md"):
            body = text(rel)
            cut = body[body.index("On that answer"):]
            self.assertIn("`## Out of scope`", cut[:900], rel)
            self.assertIn("`## Acceptance tests`", cut[:900], rel)

    # C3: a clamped value is named as such, not as ignored
    def test_the_menu_says_a_clamped_value_counts_as_three(self):
        self.assertIn("counted as 3", line("commands/setup.md", "- Arguments are `settings`"))

    # C4: at the top of the range a higher number can't lift a hold
    def test_a_higher_number_is_advised_only_below_the_top(self):
        for rel, start in (("commands/setup.md", "- Arguments are `review-rounds`"),
                           ("docs/wiki/Troubleshooting.md", "2. To allow more rounds"),
                           ("docs/wiki/Review.md", "**Round cap.**")):
            self.assertIn("below 3", line(rel, start), rel)


if __name__ == "__main__":
    unittest.main()
