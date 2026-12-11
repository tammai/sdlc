"""bench.outcome: finished, stopped at a named gate, or failed (BENCH-07 AC-005)."""
import os
import tempfile
import unittest

from bench_helpers import git
from helpers import rmtree
from bench import outcome


class OutcomeTest(unittest.TestCase):

    def setUp(self):
        self.repo = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-bench-oc-"))
        self.addCleanup(rmtree, self.repo)
        git(self.repo, "init", "-q")
        self.write("README.md", "x\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "base")
        self.base = git(self.repo, "rev-parse", "HEAD")

    def write(self, rel, text):
        p = os.path.join(self.repo, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)

    def classify(self, result, timed_out=False):
        return outcome.classify(result, timed_out, self.repo, self.base)

    def ok(self, text):
        return {"subtype": "success", "is_error": False, "result": text}

    def test_classifies_finished_stopped_by_gate_and_failed(self):
        self.assertEqual(self.classify(None, timed_out=True), ("failed", "timeout"))
        self.assertEqual(self.classify(None), ("failed", "no result"))
        self.assertEqual(self.classify({"subtype": "error_during_execution", "is_error": True, "result": "x"}),
                         ("failed", "error"))
        self.assertEqual(self.classify(self.ok("Done.")), ("failed", "nothing changed"))

        self.assertEqual(self.classify(self.ok("Waiting on the Trust anchor notice before I go on.")),
                         ("stopped", "trust_anchor"))
        self.assertEqual(self.classify(self.ok("Review cap reached: round 3 still has a high finding.")),
                         ("stopped", "review_cap"))
        self.assertEqual(self.classify(self.ok("Approve plan for 2026-12-11-m-sum? I stopped for approval.")),
                         ("stopped", "plan_approval"))
        self.assertEqual(self.classify(self.ok("Should the sum of an empty array be 0 or throw?")),
                         ("stopped", "question"))

        # an sdlc state file still active, nothing in the text: stopped, unfinished
        self.write("src/sum.ts", "export const sum = 1;\n")
        self.write(".sdlc/state/2026-12-11-m-sum.md", "# x\nStatus: active\nCurrent: Stage 3 – Review\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "wip")
        self.assertEqual(self.classify(self.ok("Done for now.")), ("stopped", "unfinished"))

        # shipped: the state file is done
        self.write(".sdlc/state/2026-12-11-m-sum.md", "# x\nStatus: done\nCurrent: Stage 4 – Ship\n")
        self.assertEqual(self.classify(self.ok("Shipped.")), ("finished", ""))

    def test_uncommitted_work_counts_as_changed(self):
        self.write("src/sum.ts", "export const sum = 1;\n")
        self.assertEqual(self.classify(self.ok("Done.")), ("finished", ""))

    def test_only_sdlc_files_changed_is_not_finished(self):
        self.write(".sdlc/notes.md", "x\n")
        self.assertEqual(self.classify(self.ok("Done.")), ("failed", "nothing changed"))


if __name__ == "__main__":
    unittest.main()
