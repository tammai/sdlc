"""Code-health fixes, review round 1 (security SEC-1): the speed-ups never hide a feature from the guards."""
import os
import sys

from helpers import PLUGIN_ROOT, ProjectTestCase, git

sys.path.insert(0, os.path.join(PLUGIN_ROOT, "hooks"))
import sdlc_layout  # noqa: E402


class ReviewRound1Test(ProjectTestCase):
    def test_a_padded_state_file_still_counts_as_active(self):  # SEC-1
        pad = "<!-- " + "x" * 6000 + " -->\n"
        self.write(".sdlc/f1/state.md", "# f1\n" + pad + "Status: active\nProcess: 3\nCurrent: Stage 2 – Build\n")
        self.assertEqual([n for n, _ in sdlc_layout.active(self.root)], ["f1"])
        self.assertEqual([n for n, _ in sdlc_layout.active_at(self.root, 2)], ["f1"])

    def test_an_empty_root_is_no_repo(self):  # code review CR-2
        import gitq
        self.assertEqual(gitq.run("", "status")[0], -1)
        self.assertIsNone(gitq.text("", "rev-parse", "HEAD"))

    def test_a_git_that_cant_run_is_unreadable_for_the_watch(self):  # code review CR-4
        import gitq
        import read_only_watch
        from unittest import mock
        git(self.root, "init", "-q")
        real = gitq.run

        def head_check_stalls(root, *args, **kw):
            return (-1, "", "timed out") if args[:2] == ("rev-parse", "-q") else real(root, *args, **kw)
        with mock.patch.object(gitq, "run", head_check_stalls):
            with self.assertRaises(RuntimeError):  # unreadable, as before: not "no HEAD"
                read_only_watch.snapshot(self.root)

    def test_the_review_gate_reads_the_stage_case_sensitively_as_before(self):  # security review r2, SEC-6's rest: the exact reading stays in sdlc_layout
        self.assertIsNone(sdlc_layout.stage_of("Current: stage 2 – Build\n", exact=True))
        self.assertEqual(sdlc_layout.stage_of("current: stage 2\nCurrent: Stage 3 – Review\n", exact=True), 3)
        self.assertEqual(sdlc_layout.stage_of("Current: stage 2 – Build\n"), 2)  # the other hooks' reading
