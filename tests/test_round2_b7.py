"""Code-health round 2, B7 (CH-16, CH-17, todo): the doc lines the report names match the code, spec 12 covers every
state.py subcommand and event, and every todo item open before this feature is done or closed with its reason."""
import os
import re
import subprocess
import unittest

from helpers import PLUGIN_ROOT

BASE = "93ad9c1"  # the feature's Base: the todo file as it stood before this feature


def read(rel):
    with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
        return f.read()


class DocsTest(unittest.TestCase):
    def test_docs_match_the_code(self):
        state = read("scripts/state.py")
        spec12 = read("docs/specs/12-control-contract.md")
        for cmd in sorted(set(re.findall(r'add_parser\("([a-z-]+)"', state))):
            with self.subTest(command=cmd):
                self.assertRegex(spec12, rf"`{cmd}\b")
        for event in sorted(set(re.findall(r'"type": "([a-z_]+)"', state))):
            with self.subTest(event=event):
                self.assertIn(f"`{event}`", spec12)
        for flag in ("--tool", "--criteria"):
            self.assertIn(flag, spec12)
        self.assertNotIn("areas of concern", read("docs/specs/05-security.md"))
        for rel in ("docs/prd.md", "docs/specs/11-multi-agent.md", "docs/wiki/Skills-and-agents.md"):
            with self.subTest(rel):
                self.assertNotRegex(read(rel), r"(?i)\bfour (extra )?agents\b")
        self.assertIn("feature-reviewer", read(".claude-plugin/marketplace.json"))
        self.assertNotIn("extracted at v1.3.0", read("docs/specs/README.md"))
        spec11 = read("docs/specs/11-multi-agent.md")
        self.assertNotIn("Ownership (AGT-FR-024)", spec11)
        for hook in ("review_rounds", "plan_approval", "guarded_changes", "read_only_watch"):
            with self.subTest(hook=hook):
                self.assertIn(hook, spec11)
                self.assertIn(hook, read("docs/wiki/Limitations.md"))
        self.assertNotRegex(read("docs/wiki/Limitations.md"), r"(?i)no hookify skill")
        ver045 = re.search(r"^\| VER-FR-045 \|.*", read("docs/specs/04-verification.md"), re.M).group(0)
        for code in ("126", "127", "9009", "124"):
            self.assertIn(code, ver045)
        readme = read("README.md")
        for cmd in ("prune", "context-diet", "knowledge-audit", "revise-claude-md", "clean-gone"):
            with self.subTest(command=cmd):
                self.assertIn(f"/sdlc:{cmd}", readme)
        health = read("docs/wiki/Health-check.md")
        for group in ("workbench", "Storybook", "PRD", "objects", "companion", "conflict"):
            with self.subTest(group=group):
                self.assertIn(group.lower(), health.lower())
        self.assertIn("`prd`", read("docs/wiki/Configuration.md"))
        self.assertNotIn("guidebook", read("docs/track-matrix.md"))
        self.assertNotRegex(read("docs/specs/rebuild-upgrade/01-shared-contracts.md"), r"qa-tester[^.\n]*removed")
        self.assertNotIn("never calls brief.py", read("docs/specs/13-domain-model.md"))
        adr = read("docs/adr/README.md")
        for n, by in (("0010", "0022"), ("0020", "0023"), ("0023", "0029")):
            row = re.search(rf"^\| \[{n}\][^\n]*$", adr, re.M).group(0)
            self.assertIn(by, row, f"ADR {n}'s row names its amendment by {by}")

    def test_todo_closed(self):
        have = subprocess.run(["git", "-C", PLUGIN_ROOT, "cat-file", "-e", f"{BASE}^{{commit}}"], capture_output=True)
        if have.returncode:
            self.skipTest(f"Base {BASE} isn't in this clone (CI checks out one commit): the todo file at Base can't be read")
        p = subprocess.run(["git", "-C", PLUGIN_ROOT, "show", f"{BASE}:.sdlc/todo.md"], capture_output=True,
                           encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stderr)
        before = [line[6:70] for line in p.stdout.splitlines() if line.startswith("- [ ] ")]
        self.assertTrue(before)
        now = read(".sdlc/todo.md")
        for item in before:
            with self.subTest(item=item):
                self.assertNotIn(f"- [ ] {item}", now)
                self.assertIn(f"- [x] {item}", now)  # done, or closed with its reason on the same item
        self.assertIn("#157", read("CHANGELOG.md"))


if __name__ == "__main__":
    unittest.main()
