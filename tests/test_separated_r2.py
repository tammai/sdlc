"""The separated layout, review round 2: the freshness hook's Stop check per package of the codebase, and verify on a
codebase that isn't cloned.

Record: .sdlc/2026-12-01-l-separated-workbench/change.md (## Review, round 2: CR2-01, CR2-02)."""
import json
import os
import shutil
import sys

from helpers import HOOKS, PLUGIN_ROOT, git, run_hook
from test_separated import CHECK, FEATURE, SeparatedCase

sys.path.insert(0, HOOKS)
sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))


class StopPerPackage(SeparatedCase):
    def hook(self, event, tool=None, **tool_input):
        payload = {"hook_event_name": event, "cwd": self.root}
        if tool:
            payload.update(tool_name=tool, tool_input=tool_input, tool_response={})
        code, out, _, err = run_hook([sys.executable, os.path.join(HOOKS, "verify_freshness.py")], payload, self.root)
        self.assertEqual(code, 0, err)
        return out

    def scopes(self):
        with open(self.path(".sdlc/.work/verify-freshness.json"), encoding="utf-8") as f:
            return json.load(f)["scopes"]

    def test_a_change_in_one_package_stales_only_that_package_named_once(self):
        """CR2-01: at Stop, a codebase package's changes are named from the workbench once, and only its own."""
        os.makedirs(os.path.join(self.src, "apps", "api"))
        with open(os.path.join(self.src, "apps", "api", "check.py"), "w", encoding="utf-8") as f:
            f.write(CHECK)
        git(self.src, "add", "-A")
        git(self.src, "commit", "-q", "-m", "api")
        self.separated_tree({"packages": [{"name": "web", "path": "apps/web", "commands": {"test": "python3 check.py"}},
                                          {"name": "api", "path": "apps/api", "commands": {"test": "python3 check.py"}}]})
        self.start_feature("myproj/apps/web/x.py myproj/apps/api/check.py")
        self.assertEqual(self.state("advance", FEATURE, "3")[0], 0)
        self.hook("PostToolUse", "Edit", file_path=self.path("tool.py"))
        self.hook("PostToolUse", "Bash", command="cd myproj && python3 check.py")
        st = self.scopes()
        self.assertFalse(st["web"]["stale"] or st["api"]["stale"], st)
        self.write("myproj/apps/web/x.py", "x = 1\n")  # no edit tool: seen at the next Stop
        self.hook("Stop")
        st = self.scopes()
        self.assertTrue(st["web"]["stale"], st)
        self.assertIn("myproj/apps/web/x.py", st["web"]["reason"])
        self.assertNotIn("apps/web/apps/web", st["web"]["reason"])
        self.assertFalse(st["api"]["stale"], st)


class UnclonedCodebase(SeparatedCase):
    def test_verify_says_the_codebase_is_not_cloned(self):
        """CR2-02: a listed codebase missing from a fresh clone of the workbench is a failure naming the fix."""
        import verify
        self.separated_tree()
        shutil.rmtree(self.path("myproj"))
        import subprocess
        subprocess.run(["git", "checkout", "-q", "-b", FEATURE], cwd=self.root, check=True)
        self.assertEqual(self.state("new", FEATURE, "--track", "M", "--risk", "low", "--task", "x | AC-001 | a")[0], 0)
        last, _ = verify.full(self.root, FEATURE, 60, whole=True)
        self.assertEqual(last["result"], "fail")
        self.assertTrue(any("not cloned" in f and "scaffold.py separated myproj" in f for f in last["failures"]),
                        last["failures"])
