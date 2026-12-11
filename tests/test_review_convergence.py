"""Issue #179: a review converges. Round 2+ is sdlc:code-reviewer, the cap offers Cut scope, text guards are best
effort, Define checks guard design, and review_rounds runs 2 to 3."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from helpers import HOOKS, PLUGIN_ROOT, ProjectTestCase, decision, rmtree, run_hook, scaffold

REPORT = os.path.join(PLUGIN_ROOT, "scripts", "review_report.py")
HOOK = [sys.executable, os.path.join(HOOKS, "review_rounds.py")]
UTF8 = {"PYTHONUTF8": "1"}  # as hooks.json runs a hook
REFS = os.path.join(PLUGIN_ROOT, "skills", "orchestrator", "references")
STATE = "# login\nStatus: active\nProcess: 3\nTrack: M\nRisk: low\nCurrent: Stage 3 – Review\n"


def text(name):
    with open(os.path.join(REFS, name), encoding="utf-8") as f:
        return f.read()


def between(body, start, end):
    i = body.index(start)
    return body[i:body.index(end, i + len(start))]


class ReviewConvergenceTest(ProjectTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._set_up = None

    def init(self):
        cls = type(self)
        if cls._set_up is None:
            made = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-convergence-"))
            cls._set_up = made
            cls.addClassCleanup(rmtree, made)
            code, out = scaffold(made, "init", "--kind", "greenfield", "--host", "claude-code")
            self.assertEqual(code, 0, out)
        shutil.copytree(cls._set_up, self.root, symlinks=True, dirs_exist_ok=True)

    def review_report(self, agent, n, findings):
        src = self.write(f"findings-{agent}-{n}.json", json.dumps({"findings": findings}))
        p = subprocess.run([sys.executable, REPORT, "--root", self.root, "login", "--agent", agent, "--round", str(n),
                            "--findings", src], capture_output=True, encoding="utf-8")
        return p.returncode, p.stdout + p.stderr

    def held_feature(self, rounds=2):
        if not os.path.exists(self.path(".sdlc/state/login.md")):
            self.write(".sdlc/state/login.md", STATE)
        for n in range(1, rounds + 1):
            self.write(f".sdlc/.work/findings/login/code-reviewer-r{n}.md", f"# r{n}\n\nVERDICT: FAIL — H1\n")

    def edit(self, reason=False):
        return decision(HOOK, "Edit", {"file_path": self.path("src/login.ts")}, self.root, reason=reason, env=UTF8)

    # AC-001
    def test_a_later_code_review_report_is_refused(self):
        self.assertEqual(self.review_report("code-reviewer", 1, [{"id": "C1", "severity": "high", "text": "x"}])[0], 0)
        code, out = self.review_report("code-reviewer", 2, [])
        self.assertEqual(code, 1, out)
        self.assertIn("sdlc:code-reviewer", out)
        self.assertFalse(os.path.exists(self.path(".sdlc/.work/findings/login/code-reviewer-r2.md")))
        self.assertEqual(self.review_report("dependency-audit", 1, [])[0], 0)
        self.assertEqual(self.review_report("dependency-audit", 2, [])[0], 0)

    # AC-002
    def test_round_two_is_sdlc_code_reviewer_in_the_flow(self):
        for name in ("flow-review.md", "s-track.md", "review-brief.md"):
            body = text(name)
            self.assertIn("from round 2 the code review is always `sdlc:code-reviewer`", body.lower(), name)
            self.assertIn("round 1's report", body, name)
        self.assertNotIn("(the built-in `code-review`: `high --max-findings all`) on the fixes", text("flow-review.md"))

    # AC-003
    def test_the_cap_offers_cut_scope(self):
        self.write(".sdlc/config.json", '{"commands": {"test": "npm test"}}')
        self.held_feature()
        verdict, reason = self.edit(reason=True)
        self.assertEqual(verdict, "deny")
        self.assertIn("cut scope", reason.lower())
        for name in ("flow-review.md", "s-track.md"):
            body = text(name)
            self.assertIn("`Cut scope`", body, name)
            self.assertIn("previous round's fixes", body, name)

    # AC-004
    def test_severity_states_the_guard_threat_model(self):
        severity = between(text("review-brief.md"), "## Severity", "## Round 2")
        for words in ("best effort", "crafted", "security boundary"):
            self.assertIn(words, severity)

    # AC-005
    def test_define_checks_guard_design(self):
        define = text("flow-define.md")  # Define's steps, a file of their own since ADR 0040
        self.assertIn("state or structural check", define)
        self.assertIn("state or structural check", text("s-track.md"))

    # AC-006
    def test_scaffold_takes_two_to_three(self):
        self.init()
        code, out, raw = scaffold(self.root, "review-rounds", "3", json=True)
        self.assertEqual((code, out["review_rounds"]), (0, 3), raw)
        code, out, raw = scaffold(self.root, "review-rounds", "4", json=True)
        self.assertEqual(code, 2, raw)
        self.assertIn("2 to 3", out["refused"])
        self.assertEqual(self.read_json(".sdlc/config.json")["review_rounds"], 3)

    # AC-007
    def test_a_value_above_three_counts_as_three(self):
        self.write(".sdlc/config.json", json.dumps({"commands": {"test": "npm test"}, "review_rounds": 5}))
        self.git("init", "-q")
        self.git("add", ".sdlc/config.json")
        self.git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "config")
        base = self.git("rev-parse", "--short", "HEAD")
        self.write(".sdlc/state/login.md", STATE + f"Base: {base}\n")
        self.held_feature(2)
        self.assertIsNone(self.edit())  # 5 counts as 3: round 3 runs without asking
        self.write(".sdlc/.work/findings/login/code-reviewer-r3.md", "# r3\n\nVERDICT: FAIL — H1\n")
        self.assertEqual(self.edit(), "deny")
        _, out, _, _ = run_hook(HOOK, {"hook_event_name": "UserPromptSubmit", "cwd": self.root,
                                       "prompt": "/sdlc:setup review-rounds 5"}, self.root, UTF8)
        self.assertIn("2 to 3", json.dumps(out))
        self.assertEqual(self.edit(), "deny")  # not a grant
        sys.path.insert(0, HOOKS)
        try:
            import review_rounds
        finally:
            sys.path.remove(HOOKS)
        self.assertEqual(review_rounds.cap_in(json.dumps({"review_rounds": 9})), 3)
        for bad in (1, 10, "4", 3.5):
            self.assertEqual(review_rounds.cap_in(json.dumps({"review_rounds": bad})), 2, bad)

    # AC-008
    def test_the_settings_row_shows_the_clamped_value(self):
        self.init()
        self.write_config(review_rounds=5)
        code, out, raw = scaffold(self.root, "settings", json=True)
        self.assertEqual(code, 0, raw)
        row = {r["name"]: r for r in out["settings"]}["review_rounds"]
        self.assertEqual(row["value"], 3)
        self.assertEqual(row["invalid"], 5)


if __name__ == "__main__":
    unittest.main()
