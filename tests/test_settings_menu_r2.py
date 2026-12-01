"""Code review round 2 of .sdlc/2026-12-01-m-setup-settings-menu: every row reports what its own reader honours,
and says when config holds a value that reader ignores."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

from helpers import PLUGIN_ROOT, ProjectTestCase, rmtree, scaffold


class SettingsRoundTwoTest(ProjectTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._set_up = None

    def init(self, into=None):
        cls = type(self)
        if cls._set_up is None:
            made = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-settings-r2-"))
            cls._set_up = made
            cls.addClassCleanup(rmtree, made)
            code, out = scaffold(made, "init", "--kind", "greenfield", "--host", "claude-code")
            self.assertEqual(code, 0, out)
        shutil.copytree(cls._set_up, into or self.root, symlinks=True, dirs_exist_ok=True)

    def rows(self, root=None):
        code, out, raw = scaffold(root or self.root, "settings", json=True)
        self.assertEqual(code, 0, raw)
        return {r["name"]: r for r in out["settings"]}

    # R2-1: a value config holds that its reader ignores is named, never shown as the default
    def test_every_ignored_value_is_named(self):
        self.init()
        bad = {"mode": "Advisory", "approval": "ML", "skip": ["code_review"], "guards": {"dependencies": "yes"},
               "team": "true", "design": "impecable", "deploy": {"target": "heroku"}, "storybook": "yes"}
        self.write_config(accept=False, **bad)
        rows = self.rows()
        for name in bad:
            self.assertIs(rows[name]["default"], False, name)
            self.assertIn("invalid", rows[name], name)

    # R2-2
    def test_a_definition_of_done_ship_rejects_is_named(self):
        self.init()
        self.write_config(done=["a — b"])
        row = self.rows()["done"]
        self.assertEqual(row["value"], [])
        self.assertIn("invalid", row)

    # R2-3
    def test_review_rounds_is_not_enforced_in_advisory(self):
        self.init()
        self.write_config(mode="advisory", review_rounds=4)
        row = self.rows()["review_rounds"]
        self.assertIs(row["enforced"], False)

    # R2-4: guards are reported as verify and ship read them, advisory or not (as scaffold.py guard does)
    def test_guards_follow_what_verify_reads(self):
        self.init()
        self.write_config(mode="advisory", guards={"ui_evidence": True})
        code, guard, raw = scaffold(self.root, "guard", json=True)
        self.assertEqual(self.rows()["guards"]["value"], guard["effective"])

    # R2-5: a workbench app repo: workbench-level rows from the workbench, the app's own rows from the app
    def test_a_workbench_app_repo_reports_each_row_from_where_it_is_read(self):
        self.write_config(workbench=True, team=True, done=["changelog line"])
        self.write("workbench.json", json.dumps({"repos": [{"name": "web", "url": "x", "role": "app", "write": True}]}))
        subprocess.run(["git", "init", "-q", self.root], check=True)
        web = self.path("web")
        os.makedirs(web)
        subprocess.run(["git", "init", "-q", web], check=True)
        self.init(into=web)
        self.write_config(root=web, design="impeccable", deploy={"target": "vercel"})
        rows = self.rows(root=web)
        self.assertIs(rows["team"]["value"], True)
        self.assertEqual(rows["done"]["value"], ["changelog line"])
        self.assertEqual(os.path.realpath(rows["team"]["at"]), os.path.realpath(self.root))
        self.assertEqual(rows["design"]["value"], "impeccable")
        self.assertEqual(rows["deploy"]["value"], "vercel")
        self.assertNotIn("at", rows["design"])

    # R2-7
    def test_deploy_with_environments_is_not_the_default(self):
        self.init()
        self.write_config(deploy={"target": "none", "environments": [{"name": "staging"}]})
        self.assertIs(self.rows()["deploy"]["default"], False)

    # R2-6
    def test_the_menu_sets_review_rounds_without_asking_again(self):
        with open(os.path.join(PLUGIN_ROOT, "commands", "setup.md"), encoding="utf-8") as f:
            branch = next(line for line in f.read().splitlines() if line.startswith("- Arguments are `settings`"))
        self.assertIn('scaffold.py" review-rounds <n>` with the number picked', branch)
        self.assertIn("`at`", branch)


if __name__ == "__main__":
    unittest.main()
