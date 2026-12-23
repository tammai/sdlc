"""The guided profile (config `profile: guided`): a user who doesn't read code. The setting, the rules the brief
carries, Ship's two stricter checks and the review cap that doesn't ask."""
import json
import os
import subprocess
import sys

import test_ship
from helpers import PLUGIN_ROOT, ProjectTestCase, decision, scaffold
from test_ship import SCRIPT, ready_feature

BRIEF = os.path.join(PLUGIN_ROOT, "scripts", "brief.py")
FINDINGS = ".sdlc/.work/findings/login/"


class ProfileSettingTest(ProjectTestCase):
    def test_setup_records_and_clears_the_profile(self):
        self.write(".sdlc/config.json", json.dumps({"commands": {"test": "npm test"}}))
        code, out, raw = scaffold(self.root, "profile", "guided", json=True)
        self.assertEqual((code, out["profile"]), (0, "guided"), raw)
        self.assertEqual(json.loads(self.read(".sdlc/config.json"))["profile"], "guided")
        self.assertNotEqual(scaffold(self.root, "profile", "expert")[0], 0)
        self.assertEqual(scaffold(self.root, "profile", "standard", json=True)[1]["profile"], "standard")
        self.assertNotIn("profile", json.loads(self.read(".sdlc/config.json")))

    def test_setup_ends_without_a_command_to_type(self):
        # 3.35.1 smoke: guided setup's last message named `/sdlc:setup settings` and `/sdlc:start`
        with open(os.path.join(PLUGIN_ROOT, "skills", "setting-up-projects", "references", "guided.md"), encoding="utf-8") as f:
            end = f.read().split("At the end,")[1]
        self.assertIn("in place of the skill's Report", end)  # the Report names `/sdlc:start`
        self.assertIn("no command to type", end)
        self.assertNotIn("/sdlc:start", end)

    def test_the_session_status_says_it_before_the_brief_is_read(self):
        # 3.35.1 smoke rerun: the first two messages of a guided change read "Define · reading · …"; they are
        # written before brief.py runs, so the rule has to be in what the session starts with
        from helpers import HOOKS, run_hook
        hook = [sys.executable, os.path.join(HOOKS, "session_status.py")]
        start = {"hook_event_name": "SessionStart", "cwd": self.root, "source": "startup"}
        self.write(".sdlc/config.json", json.dumps({"commands": {"test": "npm test"}}))
        self.assertNotIn("profile guided", run_hook(hook, start, self.root, {"PYTHONUTF8": "1"})[2])
        self.write(".sdlc/config.json", json.dumps({"commands": {"test": "npm test"}, "profile": "guided"}))
        raw = run_hook(hook, start, self.root, {"PYTHONUTF8": "1"})[2]
        self.assertIn("profile guided", raw)
        self.assertIn("from the first message", raw)

    def test_the_brief_carries_the_rules_whole_only_in_a_guided_repo(self):
        def brief():
            p = subprocess.run([sys.executable, BRIEF, "--root", self.root], capture_output=True, encoding="utf-8",
                               errors="replace")
            self.assertEqual(p.returncode, 0, p.stderr)
            return p.stdout
        self.write(".sdlc/config.json", json.dumps({"commands": {"test": "npm test"}}))
        self.assertNotIn("profile: guided", brief())
        self.write(".sdlc/config.json", json.dumps({"commands": {"test": "npm test"}, "profile": "guided"}))
        out = brief()
        self.assertIn("profile: guided", out)
        self.assertIn("what to try by hand", out)  # the last rule: the file came whole
        # 3.35.0 smoke: "Ship · done" and a file name reached the user; the flow's update prefix is named as replaced
        self.assertIn("`<Phase> · <part> · <step>` prefix", out)
        self.assertNotIn("more lines: read the file", out.split("profile: guided")[1].split("=====")[1])


class GuidedShipTest(ProjectTestCase):
    out, state_text = test_ship.ShipTest.out, test_ship.ShipTest.state_text

    def setUp(self):
        super().setUp()
        ready_feature(self)

    def guided(self):
        cfg = json.loads(self.read(".sdlc/config.json"))
        cfg["profile"] = "guided"
        self.write(".sdlc/config.json", json.dumps(cfg))

    def codes(self):
        p = subprocess.run([sys.executable, SCRIPT, "--root", self.root, "login", "--review", "Reviewed.", "--json"],
                           capture_output=True, encoding="utf-8")
        try:
            return [x["code"] for x in json.loads(p.stdout).get("problems", [])], p.stdout + p.stderr
        except ValueError:
            return [], p.stdout + p.stderr

    def deviation(self, line):
        self.write(".sdlc/login/state.md", self.state_text().replace("## Deviations\n-\n", f"## Deviations\n- {line}\n"))

    def test_no_security_review_is_not_a_way_out(self):
        self.write("src/db.py", 'q = "SELECT id FROM users WHERE n = " + n\n')
        self.deviation("no security review: it is fine")
        self.guided()
        codes, out = self.codes()
        self.assertIn("security_review_owed", codes, out)

    def test_a_security_finding_left_after_the_closing_check_is_cut_not_ticketed(self):
        self.write(FINDINGS + "security-r1.md", "# Security\n\n- S1 (high, bug): leak\n\nVERDICT: FAIL — S1\n")
        self.write(FINDINGS + "code-reviewer-r2.md", "# Closing\n\n- S1 (high, bug): still leaks\n\nVERDICT: FAIL — S1\n")
        self.deviation("waived round 2: S1 — tickets")
        self.guided()
        codes, out = self.codes()
        self.assertIn("guided_security_not_cut", codes, out)
        self.write(".sdlc/login/state.md", self.state_text().replace("— tickets", "— cut"))
        codes, out = self.codes()
        self.assertEqual(codes, [], out)

    def test_other_findings_ship_as_tickets_and_a_standard_repo_is_unchanged(self):
        self.write(FINDINGS + "code-reviewer-r1.md", "# Code\n\n- B1 (high, bug): sum\n\nVERDICT: FAIL — B1\n")
        self.write(FINDINGS + "code-reviewer-r2.md", "# Closing\n\n- B1 (high, bug): sum\n\nVERDICT: FAIL — B1\n")
        self.deviation("waived round 2: B1 — tickets")
        self.guided()
        self.assertEqual(self.codes()[0], [])


class GuidedCapTest(ProjectTestCase):
    STATE = "# login\nStatus: active\nProcess: 3\nTrack: M\nRisk: low\nCurrent: Stage 3 – Review\nBase: {base}\n"

    def start(self, **config):
        self.write(".sdlc/config.json", json.dumps({"commands": {"test": "npm test"}, **config}))
        self.write(".gitignore", ".sdlc/.work/\n")
        git = ["git", "-C", self.root, "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run(git + ["init", "-q", "-b", "main"], check=True)
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["commit", "-qm", "base"], check=True)
        base = subprocess.run(git + ["rev-parse", "HEAD"], capture_output=True, encoding="utf-8").stdout.strip()
        self.write(".sdlc/state/login.md", self.STATE.format(base=base))
        for n in (1, 2):
            self.write(f"{FINDINGS}code-reviewer-r{n}.md", f"# r{n}\n\nVERDICT: FAIL — 1 high: H1\n")

    def tool(self, name, **tool_input):
        return decision("review_rounds.py", name, tool_input, self.root, reason=True)

    def test_at_the_cap_a_guided_feature_goes_on_without_a_question_but_gets_no_further_round(self):
        self.start(profile="guided")
        self.assertIsNone(self.tool("Edit", file_path=self.path("src/a.py"))[0])
        self.assertIsNone(self.tool("Bash", command="git status")[0])
        verdict, reason = self.tool("Agent", subagent_type="sdlc:code-reviewer", prompt="round 3")
        self.assertEqual(verdict, "deny")
        self.assertIn("no further review round", reason)
        self.assertNotIn("AskUserQuestion", reason)

    def test_a_profile_written_during_the_feature_does_not_lift_the_hold(self):
        self.start()
        self.write(".sdlc/config.json", json.dumps({"commands": {"test": "npm test"}, "profile": "guided"}))
        verdict, reason = self.tool("Edit", file_path=self.path("src/a.py"))
        self.assertEqual(verdict, "deny")
        self.assertIn("AskUserQuestion", reason)
