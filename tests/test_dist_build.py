"""dist_build.py: the dist branch's tree keeps what the three plugins read at run time, and nothing a kept file names goes missing."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from helpers import PLUGIN_ROOT

SCRIPT = os.path.join(PLUGIN_ROOT, ".github", "scripts", "dist_build.py")


def run(*args):
    return subprocess.run([sys.executable, SCRIPT] + list(args), capture_output=True, text=True, encoding="utf-8",
                          cwd=PLUGIN_ROOT, timeout=120)


class DistBuildTest(unittest.TestCase):

    def test_this_checkout_passes(self):
        p = run("check")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_build_keeps_the_three_plugins_and_drops_the_rest(self):
        out = tempfile.mkdtemp(prefix="sdlc-dist-")
        self.addCleanup(shutil.rmtree, out, ignore_errors=True)
        p = run("build", out)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        for kept in (".claude-plugin/plugin.json", "hooks/hooks.json", "hooks/sg-python.sh", "scripts/verify.py",
                     "scripts/contracts/v1/contracts.py", "docs/adr/0001-project-setup-upgrade-eject.md",
                     "plugins/sdlc-extras/.claude-plugin/plugin.json", "plugins/sdlc-stepper/hooks/register.tsx"):
            self.assertTrue(os.path.isfile(os.path.join(out, kept)), kept)
        for dropped in ("tests", ".sdlc", "hosts", "docs/wiki", "scripts/contracts/v1/fixtures", "scripts/hosts.py",
                        "CONTRIBUTING.md", "plugins/sdlc-stepper/tests"):
            self.assertFalse(os.path.exists(os.path.join(out, dropped)), dropped)
        with open(os.path.join(out, ".claude-plugin", "marketplace.json"), encoding="utf-8") as f:
            plugins = json.load(f)["plugins"]
        for entry in plugins:
            self.assertTrue(os.path.isdir(os.path.join(out, entry["source"])), entry["source"])
        self.assertEqual([e["name"] for e in plugins], ["sdlc", "sdlc-extras", "sdlc-stepper"])

    def test_a_kept_file_naming_a_dropped_one_fails(self):
        src = tempfile.mkdtemp(prefix="sdlc-dist-src-")
        self.addCleanup(shutil.rmtree, src, ignore_errors=True)
        for rel, text in (("skills/a/SKILL.md", "Read ${CLAUDE_PLUGIN_ROOT}/docs/adr/9999-gone.md first."),
                          ("docs/adr/9999-gone.md", "dropped")):
            os.makedirs(os.path.dirname(os.path.join(src, rel)), exist_ok=True)
            with open(os.path.join(src, rel), "w", encoding="utf-8") as f:
                f.write(text)
        p = run("check", "--source", src)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("skills/a/SKILL.md:1: names docs/adr/9999-gone.md, which the allowlist leaves out", p.stdout)


if __name__ == "__main__":
    unittest.main()
