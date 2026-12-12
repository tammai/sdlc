"""Define settles a change's platforms and child-process lifetimes before Build, and Review keeps to them: in a
2026-12-11 feature that spawned processes with no such decision, review rounds kept finding one more platform or
orphan case until the user cut scope twice."""
import os
import unittest

from helpers import PLUGIN_ROOT

REFS = os.path.join(PLUGIN_ROOT, "skills", "orchestrator", "references")


def text(*parts):
    with open(os.path.join(PLUGIN_ROOT, *parts), encoding="utf-8") as f:
        return " ".join(f.read().split())


class ProcessPlatformDecisionsTest(unittest.TestCase):
    def test_define_records_platforms_and_how_each_child_process_ends(self):
        for body in (text("skills", "orchestrator", "references", "flow-define.md"),
                     text("skills", "orchestrator", "references", "s-track.md")):
            self.assertIn("starts processes or names platforms", body)
            self.assertIn("the platforms it supports", body)
            self.assertIn("how each child process ends", body)

    def test_review_tickets_a_finding_on_a_platform_left_out(self):
        for parts in (("skills", "orchestrator", "references", "review-brief.md"), ("agents", "code-reviewer.md"),
                      ("hosts", "cursor", "agents", "code-reviewer.md")):
            body = text(*parts)
            self.assertIn("a platform `## Out of scope` leaves out", body, parts)
            self.assertIn("is a ticket", body, parts)


if __name__ == "__main__":
    unittest.main()
