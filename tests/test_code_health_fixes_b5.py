"""Code-health fixes B5 (CH-12): the dead code the report found is gone."""
import os
import subprocess
import unittest

from helpers import PLUGIN_ROOT

DEAD = {
    "analyze_security_concerns": "hooks/",
    "save_baseline_sha": "hooks/",
    "extract_file_paths_from_diff": "hooks/",
    "PATTERNS_BASENAMES": "hooks/",
    "atomic_check_counter": "hooks/",
    "TELEMETRY_DISABLE_ENV_VARS": "skills/",
    "isTruthyEnv": "skills/",
    "'blocked'": "plugins/sdlc-stepper/",
}


def grep(word, where):
    p = subprocess.run(["git", "-C", PLUGIN_ROOT, "grep", "-n", "-F", word, "--", where],
                       capture_output=True, encoding="utf-8", errors="replace")
    return p.stdout


def read(rel):
    with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
        return f.read()


class CleanupTest(unittest.TestCase):
    def test_dead_symbols_are_gone(self):
        for word, where in DEAD.items():
            with self.subTest(word):
                self.assertEqual(grep(word, where), "")
        self.assertNotIn("Kill any existing server", read("skills/brainstorming/scripts/start-server.sh"))
        self.assertNotIn("module.exports", read("skills/brainstorming/scripts/helper.js"))
        self.assertNotIn("module.exports", read("skills/brainstorming/scripts/server.cjs"))
        self.assertIn("nextReconnectDelay(", read("skills/brainstorming/scripts/helper.js"))  # still used there
