"""The process text an M or S feature reads stays lean: every call re-reads it (2026-12-11 audit, BENCH-03: the process
text was 85k of the session's 101k tool-result characters). A cap fails the suite when the text grows back."""
import os
import unittest

from helpers import PLUGIN_ROOT

REFS = os.path.join(PLUGIN_ROOT, "skills", "orchestrator", "references")
M_FLOW = ("flow.md", "flow-define.md", "flow-build.md", "flow-review.md", "flow-ship.md")
M_FLOW_CAP = 54500
S_TRACK_CAP = 13500


def size(name):
    with open(os.path.join(REFS, name), encoding="utf-8") as f:
        return len(f.read())


class ProcessTextSizeTest(unittest.TestCase):
    def test_the_m_flow_files_stay_under_their_cap(self):
        total = sum(size(n) for n in M_FLOW)
        self.assertLessEqual(total, M_FLOW_CAP, f"M flow files are {total} characters")

    def test_the_s_track_stays_under_its_cap(self):
        self.assertLessEqual(size("s-track.md"), S_TRACK_CAP)


if __name__ == "__main__":
    unittest.main()
