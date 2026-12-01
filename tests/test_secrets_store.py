"""Where a project's secrets live (ADR 0033): setup's secrets step, /sdlc:setup secrets, and the Bitwarden reference
whose Define checks brief.py prints."""
import os
import re
import unittest

from helpers import PLUGIN_ROOT


def read(rel):
    with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
        return f.read()


def section(text, heading):
    m = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1) if m else ""


class SecretsStoreTest(unittest.TestCase):
    def test_setup_asks_the_secrets_step(self):
        skill = read("skills/setting-up-projects/SKILL.md")
        rows = [line.split("|")[1].strip() for line in skill.splitlines() if line.startswith("| `")]
        self.assertIn("`secrets`", rows)
        self.assertLess(rows.index("`deploy`"), rows.index("`secrets`"))  # asked after deploy, before finalize
        self.assertLess(rows.index("`secrets`"), rows.index("`finalize`"))
        self.assertIn("secrets store", section(skill, "Hard stops (always ask)"))
        self.assertIn("`/sdlc:setup <step>`", skill)
        step = read("skills/setting-up-projects/references/secrets.md")
        self.assertIn("**Ask first** (hard stop)", step)
        self.assertIn("$S secrets --store", step)
        self.assertIn("Never read or print a secret's value", step)
        self.assertIn("a dialog of its own", step)  # 3.20.1 C10: bundled, it lost its bitwarden option

    def test_every_store_the_script_takes_is_offered(self):
        import sys
        sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))
        import scaffold  # noqa: PLC0415
        step = read("skills/setting-up-projects/references/secrets.md")
        for store in scaffold.SECRET_STORES:
            self.assertIn(f"| `{store}` |", step)
        for name in os.listdir(os.path.join(PLUGIN_ROOT, "skills/orchestrator/references/secrets")):
            self.assertIn(name[:-3], scaffold.SECRET_STORES, name)  # a reference only for a store setup can record

    def test_setup_secrets_reaches_the_step(self):
        command = read("commands/setup.md")
        self.assertRegex(command, r'argument-hint: ".*\| secrets\b')
        self.assertIn("Arguments are `secrets`", command)
        self.assertIn("design, storybook, deploy, secrets, objects", command)

    def test_bitwarden_reference_keeps_secrets_out_of_the_session(self):
        checks = section(read("skills/orchestrator/references/secrets/bitwarden.md"), "Define checks")
        for needle in ("bws run --", "bws secret get", "BWS_ACCESS_TOKEN", ".env.example", "machine account"):
            self.assertIn(needle, checks)
        self.assertIn("Bitwarden", read("skills/orchestrator/references/integrations.md"))


if __name__ == "__main__":
    unittest.main()
