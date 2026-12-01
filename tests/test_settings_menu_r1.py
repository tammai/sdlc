"""Code review round 1 of .sdlc/2026-12-01-m-setup-settings-menu: rows that must report what is enforced, and the
menu's per-setting value steps."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

from helpers import PLUGIN_ROOT, ProjectTestCase, rmtree, scaffold


class SettingsRoundOneTest(ProjectTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._set_up = None

    def init(self, into=None):
        cls = type(self)
        if cls._set_up is None:
            made = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-settings-r1-"))
            cls._set_up = made
            cls.addClassCleanup(rmtree, made)
            code, out = scaffold(made, "init", "--kind", "greenfield", "--host", "claude-code")
            self.assertEqual(code, 0, out)
        shutil.copytree(cls._set_up, into or self.root, symlinks=True, dirs_exist_ok=True)

    def rows(self, root=None, expect=0):
        code, out, raw = scaffold(root or self.root, "settings", json=True)
        self.assertEqual(code, expect, raw)
        return out if expect else {r["name"]: r for r in out["settings"]}

    # CR-1
    def test_advisory_reports_approval_and_team_as_not_enforced(self):
        self.init()
        self.write_config(mode="advisory", approval="ml", guards={"dependencies": True}, team=True)
        rows = self.rows()
        self.assertEqual(rows["mode"]["value"], "advisory")
        for name, value, asked in (("approval", "high-risk", "ml"), ("team", False, True)):  # guards: round 2
            self.assertEqual(rows[name]["value"], value, name)
            self.assertEqual(rows[name]["asked"], asked, name)
            self.assertIs(rows[name]["enforced"], False, name)

    # CR-2
    def test_objects_is_off_in_a_spec_backed_repo_or_with_a_bad_path(self):
        self.init()
        self.write_config(objects="../outside.md")
        row = self.rows()["objects"]
        self.assertIs(row["value"], False)
        self.assertEqual(row["asked"], "../outside.md")
        self.write_config(objects=True)
        self.write("acceptance/manifest.json", "{}")
        row = self.rows()["objects"]
        self.assertIs(row["value"], False)
        self.assertIn("spec-backed", row["note"])

    # CR-5
    def test_setup_in_progress_is_reported(self):
        self.init()  # init alone leaves setup in progress
        code, out, raw = scaffold(self.root, "settings", json=True)
        self.assertEqual(code, 0, raw)
        self.assertEqual(out["setup"], "in_progress")

    # CR-6
    def test_an_ignored_review_rounds_value_is_shown(self):
        self.init()
        self.write_config(review_rounds="4")
        row = self.rows()["review_rounds"]
        self.assertEqual(row["value"], 2)
        self.assertIs(row["default"], False)
        self.assertEqual(row["invalid"], "4")

    # CR-7
    def test_deploy_target_none_is_the_default(self):
        self.init()
        self.write_config(deploy={"target": "none"})
        self.assertIs(self.rows()["deploy"]["default"], True)

    # CR-9
    def test_review_rounds_says_when_a_raise_applies(self):
        self.init()
        self.assertIn("typed", self.rows()["review_rounds"]["applies"])

    # CR-4
    def test_the_menu_names_each_settings_value_step(self):
        with open(os.path.join(PLUGIN_ROOT, "commands", "setup.md"), encoding="utf-8") as f:
            branch = next(line for line in f.read().splitlines() if line.startswith("- Arguments are `settings`"))
        for words in ("multiSelect", "the guard, then on or off", "no value question", "in_progress"):
            self.assertIn(words, branch)


if __name__ == "__main__":
    unittest.main()
