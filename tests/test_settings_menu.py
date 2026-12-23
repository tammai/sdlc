"""`scaffold.py settings` and `/sdlc:setup settings` (.sdlc/2026-12-01-m-setup-settings-menu): what each setting is
now, whether it's the default, and the command that changes it."""
import hashlib
import json
import os
import shutil
import tempfile
import unittest

from helpers import PLUGIN_ROOT, ProjectTestCase, rmtree, scaffold

NAMES = ["mode", "profile", "skip", "approval", "guards", "review_rounds", "team", "models", "review_budget", "control_app", "done", "design", "storybook", "deploy",
         "secrets", "objects"]


class SettingsMenuTest(ProjectTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._set_up = None

    def init(self):
        cls = type(self)
        if cls._set_up is None:
            made = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-settings-setup-"))
            cls._set_up = made
            cls.addClassCleanup(rmtree, made)
            code, out = scaffold(made, "init", "--kind", "greenfield", "--host", "claude-code")
            self.assertEqual(code, 0, out)
        shutil.copytree(cls._set_up, self.root, symlinks=True, dirs_exist_ok=True)

    def settings(self, expect=0):
        code, out, raw = scaffold(self.root, "settings", json=True)
        self.assertEqual(code, expect, raw)
        self.assertIsNotNone(out, raw)
        return out

    def rows(self):
        return {r["name"]: r for r in self.settings()["settings"]}

    # AC-001
    def test_lists_every_setting_at_its_default(self):
        self.init()
        out = self.settings()
        self.assertEqual([r["name"] for r in out["settings"]], NAMES)
        for r in out["settings"]:
            self.assertTrue(r["default"], r)
            self.assertTrue(r["change"].startswith("/sdlc:setup "), r)
            self.assertNotIn("pending", r)
        rows = {r["name"]: r for r in out["settings"]}
        self.assertEqual(rows["mode"]["value"], "full")
        self.assertEqual(rows["review_rounds"]["value"], 2)
        self.assertEqual(rows["approval"]["value"], "high-risk")
        self.assertIn("commands", out["by_hand"]["keys"])

    # AC-002
    def test_an_override_shows_its_value_not_the_default(self):
        self.init()
        self.write_config(review_rounds=3, approval="ml", guards={"dependencies": True}, team=True)
        rows = self.rows()
        for name, value in (("review_rounds", 3), ("approval", "ml"), ("guards", ["dependencies"]), ("team", True)):
            self.assertEqual(rows[name]["value"], value, name)
            self.assertFalse(rows[name]["default"], name)
        self.assertTrue(rows["mode"]["default"])

    # AC-003
    def test_an_unaccepted_relaxation_shows_as_pending(self):
        self.init()
        self.write_config(mode="advisory", accept=False)
        mode = self.rows()["mode"]
        self.assertEqual(mode["value"], "full")
        self.assertEqual(mode["asked"], "advisory")
        self.assertTrue(mode["pending"])

    # AC-004
    def test_refuses_before_setup(self):
        out = self.settings(expect=2)
        self.assertIn("/sdlc:setup", out["refused"])

    # AC-005
    def test_writes_nothing(self):
        self.init()
        self.write_config(mode="advisory", accept=False)

        def snapshot():
            seen = {}
            for rel in (".sdlc/config.json", ".sdlc/scaffold.lock.json", ".sdlc/.work/trust-anchor.json"):
                full = self.path(rel)
                seen[rel] = hashlib.sha256(open(full, "rb").read()).hexdigest() if os.path.exists(full) else None
            return seen
        before = snapshot()
        self.settings()
        self.assertEqual(snapshot(), before)

    # AC-006
    def test_setup_command_offers_the_menu(self):
        with open(os.path.join(PLUGIN_ROOT, "commands", "setup.md"), encoding="utf-8") as f:
            text = f.read()
        hint = next(line for line in text.splitlines() if line.startswith("argument-hint:"))
        self.assertIn("settings", hint)
        branch = next(line for line in text.splitlines() if line.startswith("- Arguments are `settings`"))
        self.assertIn('scaffold.py" settings', branch)
        self.assertIn("never edit `.sdlc/config.json`", branch)


if __name__ == "__main__":
    unittest.main()
