"""scripts/ship.py holds Review's gate: it refuses while the latest round of review reports has a verdict that isn't
PASS and the user hasn't waived that round, and from a passing Review it moves the feature to Ship itself, so the flow
needs no separate `state.py advance <f> 4` call."""
import json
import os
import subprocess
import sys

from helpers import PLUGIN_ROOT, ProjectTestCase
from test_ship import SCRIPT, ShipTest, ready_feature

FINDINGS = ".sdlc/.work/findings/login/"
REFS = os.path.join(PLUGIN_ROOT, "skills", "orchestrator", "references")


class ReviewGateTest(ProjectTestCase):
    out, state_text = ShipTest.out, ShipTest.state_text

    def setUp(self):
        super().setUp()
        ready_feature(self)

    def at(self, stage):
        text = self.state_text().replace("Current: Stage 2 – Build", stage)
        self.write(".sdlc/login/state.md", text)

    def report(self, name, verdict):
        self.write(FINDINGS + name, f"# Review\n\n- B1 (high, bug): wrong sum\n\nVERDICT: {verdict}\n")

    def ship(self, *extra):
        p = subprocess.run([sys.executable, SCRIPT, "--root", self.root, "login", *extra], capture_output=True,
                           encoding="utf-8")
        return p.returncode, p.stdout + p.stderr

    def assert_moved_nothing(self, stage):
        text = self.state_text()
        self.assertIn(f"Current: {stage}", text)
        self.assertNotIn("Status: done", text)
        self.assertEqual(self.out("diff", "--cached", "--name-only"), "")
        self.assertEqual(self.out("branch", "--show-current").strip(), "main")

    def test_a_failing_latest_review_verdict_is_refused_and_moves_nothing(self):
        self.at("Current: Stage 3 – Review")
        self.report("code-reviewer-r1.md", "FAIL — B1")
        code, out = self.ship()
        self.assertEqual(code, 1, out)
        self.assertIn("code-reviewer-r1.md", out)
        self.assert_moved_nothing("Stage 3")
        code, out = self.ship("--json")
        self.assertEqual(code, 1, out)
        self.assertIn("review_not_passed", [p["code"] for p in json.loads(out)["problems"]])
        # an S change reviews in Build: the same report there is refused too
        self.write(".sdlc/login/state.md", self.state_text().replace("Current: Stage 3 – Review", "Current: Stage 2 – Build"))
        code, out = self.ship()
        self.assertEqual(code, 1, out)
        self.assert_moved_nothing("Stage 2")
        # a report with no verdict line isn't a pass
        self.write(FINDINGS + "code-reviewer-r1.md", "# Review\n\nno findings\n")
        self.assertEqual(self.ship()[0], 1)

    def test_a_passing_review_ships_straight_from_review(self):
        self.at("Current: Stage 3 – Review")
        self.report("code-reviewer-r1.md", "FAIL — B1")
        self.report("security-r1.md", "PASS")
        self.report("code-reviewer-r2.md", "PASS")  # round 2 reruns only the review that failed
        code, out = self.ship("--note", "reviews passed")
        self.assertEqual(code, 0, out)
        text = self.state_text()
        self.assertIn("Current: Stage 4", text)
        self.assertIn("Status: done", text)

    def test_only_a_waiver_of_the_latest_round_ships(self):
        self.at("Current: Stage 3 – Review")
        self.report("code-reviewer-r2.md", "FAIL — B1")
        self.write(".sdlc/login/state.md", self.state_text().replace(
            "## Deviations\n-\n", "## Deviations\n- waived round 1: B1 — the user accepts the rounding\n"))
        code, out = self.ship()
        self.assertEqual(code, 1, out)  # round 1's waiver doesn't cover round 2
        self.assertIn("code-reviewer-r2.md", out)
        self.assert_moved_nothing("Stage 3")
        self.write(".sdlc/login/state.md", self.state_text().replace("waived round 1", "waived round 2"))
        code, out = self.ship()
        self.assertEqual(code, 0, out)
        self.assertIn("Current: Stage 4", self.state_text())

    def test_review_moves_to_ship_through_ships_own_call(self):
        def text(name):
            with open(os.path.join(REFS, name), encoding="utf-8") as f:
                return f.read()
        for name in ("flow.md", "flow-review.md"):
            self.assertNotIn("advance <f> 4", text(name), name)
        self.assertIn("refuses while the latest round", text("flow-review.md"))
        self.assertIn("refuses while the latest round", text("flow-ship.md"))
