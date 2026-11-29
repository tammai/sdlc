"""scaffold.py guardrails --render and doctor's guardrails row: setup writes every guardrail itself (3.12.0 smoke C3)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from helpers import PLUGIN_ROOT, ProjectTestCase, git, rmtree, scaffold

DOCTOR = os.path.join(PLUGIN_ROOT, "scripts", "doctor.py")


class GuardrailsRenderTest(ProjectTestCase):
    """Also the fixture of test_guardrails_render_review.py."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._set_up = {}  # (host, complete) -> a set-up repo, built once for the class (code health CH-14)
        cls.addClassCleanup(lambda: [rmtree(d) for d in cls._set_up.values()])

    def sc(self, *args):
        """scaffold.py's (exit code, JSON report) on the project; it never crashes."""
        code, data, out = scaffold(self.root, *args, json=True)
        self.assertNotIn("Traceback", out)
        self.assertIsNotNone(data, out)
        return code, data

    def doctor(self):
        p = subprocess.run([sys.executable, DOCTOR, "--root", self.root], capture_output=True, encoding="utf-8",
                           errors="replace", env={**os.environ, "CLAUDE_PLUGIN_ROOT": PLUGIN_ROOT})
        self.assertNotIn("Traceback", p.stderr)
        return p.returncode, json.loads(p.stdout)

    def set_up(self, host="claude-code", complete=True):
        """A git repo set up by scaffold.py for `host`, finalized when `complete`: built once per class, then copied
        into the test's project (init and finalize write no absolute path)."""
        made = type(self)._set_up.get((host, complete))
        if made is None:
            made = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-guardrails-setup-"))
            type(self)._set_up[(host, complete)] = made
            git(made, "init", "-q")
            steps = [["init", "--kind", "greenfield", "--docs-dir", "docs/sdlc", "--host", host]]
            for args in steps + ([["step-done", "finalize", "--complete"]] if complete else []):
                code, out = scaffold(made, *args)
                self.assertNotIn("Traceback", out)
        shutil.copytree(made, self.root, symlinks=True, dirs_exist_ok=True)

    def lock(self):
        return self.read_json(".sdlc/scaffold.lock.json")

    def listed(self):
        return [g["dest"] for g in self.sc("guardrails")[1]["guardrails"]]

    def test_render_writes_every_guardrail_and_keeps_edited_ones(self):
        self.set_up(complete=False)
        dests = self.listed()
        self.assertGreater(len(dests), 5)
        code, out = self.sc("guardrails", "--render")
        self.assertEqual(code, 0, out)
        self.assertEqual(sorted(out["rendered"]), sorted(dests))
        lock = self.lock()
        for d in dests:
            self.assertTrue(os.path.isfile(self.path(d)), d)
            self.assertEqual(lock["files"][d]["class"], "seeded")
        with open(self.path(dests[0]), "a", encoding="utf-8") as f:
            f.write("\nTeam note.\n")
        code, out = self.sc("guardrails", "--render")
        self.assertIn(dests[0], out["kept"])
        self.assertIn("Team note.", self.read(dests[0]))
        self.assertEqual(self.sc("guardrails")[1].get("rendered"), None)  # plain: writes nothing

    def test_doctor_warns_when_guardrails_were_never_written(self):
        self.set_up()
        checks = {c["check"]: c for c in self.doctor()[1]["checks"]}
        row = checks.get("guardrails")
        self.assertIsNotNone(row, sorted(checks))
        self.assertEqual(row["status"], "warn")
        self.assertIn(str(len(self.listed())), row["detail"])
        self.assertIn("guardrails --render", row["fix"])
        self.sc("guardrails", "--render")
        for x in ("sdlc", "sdlc-code-style", "sdlc-tests", "sdlc-migrations", "sdlc-sensitive", "sdlc-ci", "sdlc-ui"):
            self.sc("render", f"templates/project/rules/{x[5:] or 'sdlc'}.md", f".claude/rules/{x}.md")
        checks = {c["check"]: c for c in self.doctor()[1]["checks"]}
        self.assertEqual(checks["guardrails"]["status"], "ok", checks["guardrails"])


if __name__ == "__main__":
    unittest.main()
