"""3.19.0 smoke test C10 and G6: the settings menu's table never reached the user, because text written before a
question dialog can be hidden. The settings go inside the dialog, and the table ends the menu as the reply's text."""
import os
import unittest

from helpers import PLUGIN_ROOT


class SettingsMenuShownTest(unittest.TestCase):
    def branch(self):
        with open(os.path.join(PLUGIN_ROOT, "commands", "setup.md"), encoding="utf-8") as f:
            return next(line for line in f.read().splitlines() if line.startswith("- Arguments are `settings`"))

    def test_the_settings_go_inside_the_dialog_and_end_the_menu(self):
        branch = self.branch()
        self.assertIn("each group option's description lists that group's rows", branch)
        self.assertIn("`preview`", branch)
        self.assertIn("end with the whole table as your reply's text", branch)
        self.assertNotIn("Show its rows as one table", branch)


if __name__ == "__main__":
    unittest.main()
