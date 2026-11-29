"""Code-health round 2, B1 (CH-1, #157, todo): one active rule for the guards and the commit-review gate; a web-fetch
dispatch needs no model; CI's baseline growth check fails closed when it can't read the base."""
import glob
import json
import os
import re
import subprocess
import sys
import unittest

from helpers import HOOKS, PLUGIN_ROOT, ProjectTestCase

sys.path.insert(0, HOOKS)
import model_router  # noqa: E402
import sdlc_layout  # noqa: E402
import sdlc_review_gate  # noqa: E402

SCRIPT = os.path.join(PLUGIN_ROOT, "templates", "project", "ci", "invariants.py")
STATE = "# login\nStatus: {status}\nProcess: 3\nRisk: high\nBase: {base}\nCurrent: Stage 4 – Ship\n"
BASELINE = ("# Known failures baseline\n\n## Failing tests\n\n| Package | Test (file › name) | Failure, one line | Since |\n"
            "|---|---|---|---|\n{rows}\n")
# A hook's own copy of the state file's Status or Base rule: sdlc_layout holds the one copy
OWN_RULE = re.compile(r"""r["']\^[-+]?(Status|Base):""")


class GuardTest(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.git("init", "-q", "-b", "main")
        self.write("a.ts", "one\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "a")
        self.base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "-b", "feature")

    def test_one_active_rule_for_guards_and_gate(self):
        self.write(".sdlc/login/state.md", STATE.format(status="active - paused", base=self.base))
        self.assertEqual([n for n, _ in sdlc_layout.active(self.root)], ["login"])
        self.write("src/list.ts", "sort\n")
        self.git("add", "src/list.ts")
        self.git("commit", "-q", "-m", "list")
        plan = sdlc_review_gate.decide(self.root, [self.git("rev-parse", "--short", "HEAD")], set())
        self.assertFalse(plan["defer"])  # the guards see an active feature, so the gate reviews its commit
        self.assertTrue(plan["active"])
        for path in sorted(glob.glob(os.path.join(HOOKS, "*.py"))):
            if os.path.basename(path) == "sdlc_layout.py":
                continue
            with self.subTest(os.path.basename(path)), open(path, encoding="utf-8") as f:
                self.assertIsNone(OWN_RULE.search(f.read()))
        from helpers import run_hook  # the trust anchor anchors it too (review r1 L4)
        run_hook([sys.executable, os.path.join(HOOKS, "trust_anchor.py")],
                 {"hook_event_name": "Stop", "cwd": self.root, "stop_hook_active": False}, self.root)
        with open(os.path.join(self.root, ".sdlc", ".work", "trust-anchor.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f).get("login", {}).get("status"), "active")
        self.assertEqual(sdlc_layout.base_of(f"Base: `{self.base[:7]}`\n"), self.base[:7])
        self.assertIsNone(sdlc_layout.base_of("Base: none\n"))

    def test_web_fetch_needs_no_model(self):
        self.assertIsNone(model_router.problem({"subagent_type": "web-fetch"}, ["Status: active\n"]))
        self.assertIsNotNone(model_router.problem({"subagent_type": "general-purpose"}, ["Status: active\n"]))

    def test_ci_growth_check_fails_closed(self):
        def check(base, *args):
            p = subprocess.run([sys.executable, SCRIPT, "--base", base, *args], cwd=self.root, capture_output=True,
                               encoding="utf-8")
            return p.returncode, p.stdout
        self.write(".sdlc/baseline.md", BASELINE.format(rows="| api | t.py › test_a | boom | abc |"))
        self.git("add", ".sdlc/baseline.md")
        code, out = check("0" * 40, "--json")  # a base this clone doesn't have (a shallow CI checkout)
        self.assertEqual(code, 1, out)
        self.assertIn('"baseline_unchecked"', out)  # the stable code, as --json prints it
        self.assertEqual(check(self.base), (0, "sdlc invariants: ok\n"))  # base exists, no baseline there yet


if __name__ == "__main__":
    unittest.main()
