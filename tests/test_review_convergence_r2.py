"""Issue #179, review round 2 (R2-C1): a scope cut leaves a record verify.py passes on."""
import json
import os
import subprocess
import sys
import unittest

from helpers import PLUGIN_ROOT, ProjectTestCase

SCRIPT = os.path.join(PLUGIN_ROOT, "scripts", "verify.py")
STATE = "# Feature: login\nStatus: active\nProcess: 3\nCurrent: Stage 2 – Build\nBase: {base}\n"
RUN = "python3 -c \"import os, sys; sys.exit(0 if os.path.exists('done') else 1)\""  # passes once the code is in
ROW = f"| AC | Test | Run |\n|---|---|---|\n| AC-001 | tests/t.py › ok | `{RUN}` |\n"


def text(rel):
    with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
        return f.read()


class ScopeCutRecordTest(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.git("init", "-q", "-b", "main")
        self.write(".gitignore", ".sdlc/.work/\n")
        self.write(".sdlc/config.json", json.dumps({"commands": {"test": "python3 -c \"print('ok')\""}}))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.write(".sdlc/login/state.md", STATE.format(base=self.git("rev-parse", "HEAD")) +
                   "\n## Tasks\n\n1. **Login** — AC-001\n   - Files: `tests/t.py`, `done`\n\n## Public Surface\n\n- none\n"
                   "\n## Gate log\n-\n\n## Deviations\n\n-\n")
        self.write("tests/t.py", "")
        self.write_change("")
        code, out = self.verify("red", "AC-001")
        self.assertEqual(code, 0, out)
        self.write("done", "")

    def write_change(self, out_of_scope):
        self.write(".sdlc/login/change.md", "# Change\n\n## Decisions\n\n- Scope cut round 2: the lockout guard went.\n"
                   "\n## Acceptance criteria\n\n- **AC-001** a user logs in\n\n## Acceptance tests\n\n" + ROW +
                   "\n## Out of scope\n\n" + out_of_scope + "\n")

    def verify(self, *args):
        p = subprocess.run([sys.executable, SCRIPT, "--root", self.root, *args], capture_output=True,
                           encoding="utf-8", errors="replace")
        return p.returncode, p.stdout + p.stderr

    def cut(self, out_of_scope):
        """verify.py on a change file after a cut of what was AC-002: its row gone, `out_of_scope` naming it."""
        self.write_change(out_of_scope)
        return self.verify()

    def test_a_cut_named_by_behaviour_passes_and_by_id_does_not(self):
        code, out = self.cut("- The lockout after 5 failed logins (cut in review round 2): a todo.")
        self.assertEqual(code, 0, out)
        code, out = self.cut("- AC-002 the lockout after 5 failed logins (cut in review round 2).")
        self.assertEqual(code, 1, out)  # verify.py reads every AC id in the file: why the flow drops the id
        self.assertIn("AC-002", out)

    # R3-1: the cut task's files never change, so the drift check needs a deviation naming the task
    def test_a_cut_task_passes_with_its_scope_cut_deviation(self):
        state = self.read(".sdlc/login/state.md").replace(
            "\n## Public Surface", "2. **Lockout** — the cut criterion\n   - Files: `src/lockout.py`\n\n## Public Surface")
        self.write(".sdlc/login/state.md", state)
        code, out = self.cut("- The lockout after 5 failed logins (cut in review round 2): a todo.")
        self.assertEqual(code, 1, out)  # task 2 changed nothing: drift
        self.write(".sdlc/login/state.md", state.replace(
            "## Deviations\n\n-\n", "## Deviations\n\n- scope cut round 2 task 2 What: the lockout went. "
            "Why: its highs came from the last fixes. Effect: no lockout; a todo.\n"))
        code, out = self.cut("- The lockout after 5 failed logins (cut in review round 2): a todo.")
        self.assertEqual(code, 0, out)

    def test_the_flow_says_the_cut_ids_leave_the_change_file(self):
        for rel in ("skills/orchestrator/references/flow-review.md", "skills/orchestrator/references/s-track.md"):
            body = text(rel)
            start = body.index("On that answer")
            cut = body[start:body.index("\n", start)]  # the rest of that paragraph or step
            self.assertIn("no `AC-` id", cut, rel)
            self.assertIn("`## Review` included", cut, rel)  # R3-2
            self.assertIn("task <n> What:", cut, rel)  # R3-1
            self.assertIn("red --at", cut, rel)  # R3-3


if __name__ == "__main__":
    unittest.main()
