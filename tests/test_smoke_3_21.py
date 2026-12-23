"""Must items the 3.21.0 smoke test failed: C2 (step-done commits a brand-new repo's first step), E4 (the brief shows
the review areas the S track decides with) and K4 (a workbench's app repo isn't written on its default branch before a
feature branches it)."""
import json
import os
import subprocess
import sys

from helpers import PLUGIN_ROOT, ProjectTestCase, git, git_out
from helpers import scaffold as run_scaffold
from test_workbench import WorkbenchFeatureCase, pre_hook


class StepDoneInANewRepo(ProjectTestCase):
    def test_the_first_step_of_a_brand_new_repo_is_committed(self):
        """C2: on an unborn sdlc/setup branch, step-done still makes the step's commit."""
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "switch", "-q", "-c", "sdlc/setup")
        self.assertEqual(run_scaffold(self.root, "init", "--kind", "greenfield")[0], 0)
        self.write("README.md", "x\n")
        code, data, out = run_scaffold(self.root, "step-done", "detect", json=True,
                                       env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                                            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})
        self.assertEqual(code, 0, out)
        self.assertEqual(data.get("committed"), "chore(sdlc): setup – detect", data)
        self.assertEqual(git_out(self.root, "log", "-1", "--format=%s"), "chore(sdlc): setup – detect")


class BriefReviewAreas(ProjectTestCase):
    def test_the_brief_names_the_effective_review_areas(self):
        """E4: the default sensitive globs reach Define, so `src/token.ts` is seen to fire Security."""
        self.write(".sdlc/config.json", json.dumps({"areas": {"ui": ["web/**"]}}))
        p = subprocess.run([sys.executable, os.path.join(PLUGIN_ROOT, "scripts", "brief.py"), "--root", self.root],
                           capture_output=True, encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("===== review areas", p.stdout)
        part = p.stdout.split("===== review areas", 1)[1].split("=====", 2)[1]
        self.assertIn("**/*{secret,credential,crypto}*", part)
        self.assertIn("sensitive", part)
        self.assertIn("migrations", part)
        self.assertIn("web/**", part)  # the repo's own override, not the default

    def test_a_config_that_isnt_json_gets_no_areas_and_no_crash(self):
        self.write(".sdlc/config.json", "{not json")
        p = subprocess.run([sys.executable, os.path.join(PLUGIN_ROOT, "scripts", "brief.py"), "--root", self.root],
                           capture_output=True, encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stderr)


class WorkbenchWriteBeforeFeature(WorkbenchFeatureCase):
    def finished_setup(self):
        self.write(".sdlc/scaffold.lock.json", json.dumps({"scaffold_version": "3.21.0", "files": {},
                                                           "setup": {"complete": True, "completed_steps": []}}))
        self.state("advance", "feat", "4", "--gate", "pass", "--verified", "abc1234", "f00d")  # done is Ship's
        self.assertEqual(self.state("set", "feat", "Status", "done")[0], 0)

    def test_no_write_lands_on_an_app_repos_default_branch_before_a_feature_branches_it(self):
        """K4: with setup finished and no feature active, a write into an app repo on its default branch is denied,
        naming the order that branches it first; on another branch, or during setup, it's allowed."""
        self.finished_setup()
        reason = pre_hook(self, "Write", file_path=self.path("api/tests/test_a.py"), content="x")
        self.assertIsNotNone(reason)
        for words in ("no feature is active", "state.py", "new", "repo", "api", "main"):
            self.assertIn(words, reason)
        self.assertIsNotNone(pre_hook(self, "Bash", command="cd api && echo x > a.py"))
        self.assertIsNone(pre_hook(self, "Write", file_path=self.path("notes.md"), content="x"))  # the workbench's own
        self.assertIsNone(pre_hook(self, "Bash", command="cat api/README.md"))
        git(self.path("api"), "switch", "-q", "-c", "fix-typo")  # a branch made by hand: a trivial change goes ahead
        self.assertIsNone(pre_hook(self, "Write", file_path=self.path("api/a.py"), content="x"))
        git(self.path("api"), "switch", "-q", "main")
        os.remove(self.path(".sdlc/scaffold.lock.json"))  # setup not finished (a greenfield generator): allowed
        self.assertIsNone(pre_hook(self, "Write", file_path=self.path("api/a.py"), content="x"))

    def test_the_flow_branches_the_app_repo_before_writing_its_tests(self):
        """K4: the S track and the M/L flow branch an app repo before a test is written into it."""
        for ref in ("s-track.md", "flow-build.md"):
            with open(os.path.join(PLUGIN_ROOT, "skills", "orchestrator", "references", ref), encoding="utf-8") as f:
                text = f.read()
            self.assertIn("before writing any test or code in an app repo", text, ref)


class STrackReviewReport(ProjectTestCase):
    def test_an_s_review_on_opus_writes_its_report_where_the_gates_read_it(self):
        """E4 rerun: the S track's opus reviews (security, UI, code without the built-in skill) name the report file
        and its VERDICT line, as flow.md does, so the round cap and the trust anchor have something to read."""
        with open(os.path.join(PLUGIN_ROOT, "skills", "orchestrator", "references", "s-track.md"), encoding="utf-8") as f:
            text = f.read()
        step = text.split("5. **Review decision", 1)[1].split("\n6. ", 1)[0]
        self.assertIn(".sdlc/.work/findings/<name>/<agent>-r<N>.md", step)
        self.assertIn("VERDICT: PASS", step)
