"""ADR 0040: config `models` and `review_budget` set through scaffold.py and shown in the session status line; the
M and L flow split into flow.md (Turns, Rules) and one file per phase, which state.py advance names."""
import json
import os
import re
import subprocess
import sys
import unittest

from helpers import FLOW_FILES, HOOKS, PLUGIN_ROOT, ProjectTestCase, run_hook, scaffold

REFS = os.path.join(PLUGIN_ROOT, "skills", "orchestrator", "references")
STATE_PY = os.path.join(PLUGIN_ROOT, "scripts", "state.py")
STATE = """# login
Status: active
Track: {track}
Risk: low
Process: 3
Base: abc1234
Current: Stage 2 – Build

## Stages
- [x] 1 Define
- [ ] 2 Build
- [ ] 3 Review
- [ ] 4 Ship     — PR:

## Gate log
-
"""


def ref(name):
    with open(os.path.join(REFS, name), encoding="utf-8") as f:
        return f.read()


class PhaseFilesTest(ProjectTestCase):
    def advance(self, track, stage, current=None):
        state = STATE.format(track=track)
        if current:
            state = re.sub(r"^Current:.*$", f"Current: {current}", state, flags=re.M)
        self.write(".sdlc/state/login.md", state)
        p = subprocess.run([sys.executable, STATE_PY, "--root", self.root, "advance", "login", str(stage), "--gate",
                            "pass", "--verified", "abc1234", "f00d"], capture_output=True, encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stdout)
        return json.loads(p.stdout)["event"]

    def test_advance_names_the_next_phase_file_on_m_and_l(self):
        for track in ("M", "L"):
            for stage, name in ((3, "flow-review.md"), (4, "flow-ship.md")):
                read = self.advance(track, stage, "Stage 3 – Review" if stage == 4 else None)["read"]
                self.assertEqual(os.path.basename(read), name)
                self.assertTrue(os.path.isfile(read), read)
        self.assertNotIn("read", self.advance("S", 3))  # S reads s-track.md alone

    def test_advance_prints_the_files_the_new_phase_needs_whole(self):
        # an agent given only the path read flow-review.md to line 30 and flow-ship.md after Learn was due (#199 smoke)
        steps = self.advance("M", 3)["steps"]
        self.assertEqual(sorted(steps), ["flow-review.md", "flow-ship.md"])  # Review's end writes Learn, Ship step 1
        self.assertEqual(steps["flow-review.md"], ref("flow-review.md"))
        self.assertEqual(self.advance("M", 4, "Stage 3 – Review")["steps"], {})  # Ship's file came with advance 3
        self.assertEqual(sorted(self.advance("M", 4)["steps"]), ["flow-ship.md"])  # no review fired: from Build
        self.assertNotIn("steps", self.advance("S", 3))
        # Claude Code cuts a Bash output past 30000 characters: the biggest print (Review's and Ship's) stays under it
        self.assertLess(len(json.dumps(self.advance("M", 3), ensure_ascii=False)), 27000)

    def test_build_to_ship_refuses_when_a_review_fires(self):
        # 3.29.0 smoke E: an M feature with a Public Surface went from Build to Ship, the review table out of sight
        def refused(state):
            self.write(".sdlc/state/login.md", state)
            p = subprocess.run([sys.executable, STATE_PY, "--root", self.root, "advance", "login", "4", "--gate",
                                "pass"], capture_output=True, encoding="utf-8", errors="replace")
            return p.returncode != 0 and "a review fires" in p.stdout
        m = STATE.format(track="M")
        self.assertFalse(refused(m))  # no trigger: Ship
        self.assertFalse(refused(m + "\n## Public Surface\n- none\n"))
        self.assertTrue(refused(m + "\n## Public Surface\n- export sub — AC-001\n"))
        self.assertTrue(refused(STATE.format(track="L")))
        self.assertTrue(refused(m.replace("Risk: low", "Risk: high")))
        self.assertFalse(refused(STATE.format(track="S") + "\n## Public Surface\n- export sub — AC-001\n"))
        self.write_config(skip=["code-review"])  # a skipped review isn't owed
        self.assertFalse(refused(m + "\n## Public Surface\n- export sub — AC-001\n"))
        self.assertTrue(refused(m.replace("Risk: low", "Risk: high")))  # Security still fires

    def test_a_new_export_alone_owes_no_code_review(self):
        # 2026-12-22 benchmark: four M runs paid for a code review only because the change added a function
        git = ["git", "-C", self.root, "-c", "user.email=t@t", "-c", "user.name=t"]
        self.write("src/a.py", "def old_name():\n    return 1\n")
        subprocess.run(git + ["init", "-q"], check=True)
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["commit", "-qm", "base"], check=True)
        base = subprocess.run(git + ["rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()

        def refused(surface):
            self.write(".sdlc/state/login.md", STATE.format(track="M").replace("abc1234", base)
                       + "\n## Public Surface\n" + surface)
            p = subprocess.run([sys.executable, STATE_PY, "--root", self.root, "advance", "login", "4", "--gate",
                                "pass", "--verified", "abc1234", "f00d"],
                               capture_output=True, encoding="utf-8", errors="replace")
            return p.returncode != 0 and "a review fires" in p.stdout
        self.assertFalse(refused("- export `new_name` — AC-001\n"))  # nothing calls it yet
        self.assertTrue(refused("- export `old_name` — AC-001\n"))  # callers already depend on it
        self.assertTrue(refused("- export `new_name` — AC-001\n- command `run --fast` — AC-002\n"))
        self.assertTrue(refused("- dependency `left-pad` — AC-001\n"))

    def test_the_read_field_stays_out_of_the_control_contract(self):
        self.advance("M", 3)
        with open(self.path(".sdlc/state/login.events.jsonl"), encoding="utf-8") as f:
            event = json.loads(f.read().splitlines()[-1])
        self.assertNotIn("read", event)
        self.assertNotIn("steps", event)

    def test_each_phase_is_in_its_own_file_and_flow_md_keeps_turns_and_rules(self):
        flow = ref("flow.md")
        for heading in ("## Turns", "## Rules", "**Models:**", "## Phases"):
            self.assertIn(heading, flow)
        for heading, name in (("## Define (Stage 1)", "flow-define.md"), ("## Build (Stage 2)", "flow-build.md"),
                              ("## Review (Stage 3)", "flow-review.md"), ("## Ship (Stage 4)", "flow-ship.md")):
            self.assertNotIn(heading, flow)
            self.assertIn(name, flow)  # the Phases table names it
            body = ref(name)
            self.assertIn(heading, body)
            self.assertIn("`flow.md`", body)  # read with the Rules
            for other in FLOW_FILES[1:]:
                if other != name:
                    self.assertNotIn("\n" + ref(other).split("\n## ", 1)[1].split("\n", 1)[0], body)

    def test_no_phase_points_at_another_by_position(self):
        # a phase file can't say "below" or "above" for another phase: that text is in another file now
        for name in FLOW_FILES[1:]:
            body = ref(name)
            for stale in ("(Ship, below)", "(Review, step 1)", "back to Build (above)"):
                self.assertNotIn(stale, body, name)

    def test_the_router_and_agents_name_the_phase_files(self):
        for rel in ("skills/orchestrator/SKILL.md", "commands/start.md"):
            with open(os.path.join(PLUGIN_ROOT, rel), encoding="utf-8") as f:
                body = f.read()
            self.assertIn("flow-define.md", body, rel)
            self.assertIn("printed whole by the `state.py advance` that enters it", body, rel)
        for agent, name in (("analyst", "flow-define.md"), ("builder", "flow-build.md"), ("releaser", "flow-ship.md")):
            with open(os.path.join(PLUGIN_ROOT, "agents", f"{agent}.md"), encoding="utf-8") as f:
                body = f.read()
            self.assertIn(name, body, agent)
            self.assertNotIn("references/flow.md`", body, agent)


class SettingsTest(ProjectTestCase):
    def setUp(self):
        super().setUp()
        code, out = scaffold(self.root, "init", "--kind", "greenfield", "--host", "claude-code")
        self.assertEqual(code, 0, out)

    def config(self):
        with open(self.path(".sdlc/config.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_models_records_each_tier_and_drops_a_default(self):
        code, out, _ = scaffold(self.root, "models", "top=fable", "standard=session", json=True)
        self.assertEqual(code, 0)
        self.assertEqual(out["models"], {"top": "fable", "standard": "session"})
        scaffold(self.root, "models", "top=opus")
        self.assertEqual(self.config()["models"], {"standard": "session"})
        scaffold(self.root, "models", "standard=sonnet")
        self.assertNotIn("models", self.config())
        for bad in ("top=haiku", "standard=gpt", "middle=opus", "top"):
            code, out, _ = scaffold(self.root, "models", bad, json=True)
            self.assertNotEqual(code, 0, bad)
            self.assertIn("refused", out)

    def test_a_session_top_tier_waits_for_the_users_reply(self):
        code, out, _ = scaffold(self.root, "models", "top=session", json=True)
        self.assertEqual(code, 0)
        self.assertEqual(out["models"]["top"], "opus")  # the accepted tier holds until the trust anchor's reply
        self.assertEqual(out["asked"]["top"], "session")
        self.assertIn("trust anchor", out["pending"])
        code, out, _ = scaffold(self.root, "settings", json=True)
        row = next(r for r in out["settings"] if r["name"] == "models")
        self.assertEqual((row["value"]["top"], row["asked"]["top"], row.get("pending")), ("opus", "session", True))

    def test_review_budget_records_seconds_in_range(self):
        code, out, _ = scaffold(self.root, "review-budget", "300", json=True)
        self.assertEqual(code, 0)
        self.assertEqual((out["asked"], out["review_budget"]), (300, 120))  # longer: waits for the user's reply
        self.assertEqual(self.config()["review_budget"], 300)
        code, out, _ = scaffold(self.root, "review-budget", "60", json=True)
        self.assertEqual(out["review_budget"], 60)  # shorter: at once
        scaffold(self.root, "review-budget", "120")
        self.assertNotIn("review_budget", self.config())
        for bad in ("29", "591", "two", "-5"):
            code, out, _ = scaffold(self.root, "review-budget", bad, json=True)
            self.assertNotEqual(code, 0, bad)

    def test_settings_list_both(self):
        scaffold(self.root, "models", "top=fable")
        scaffold(self.root, "review-budget", "300")
        code, out, _ = scaffold(self.root, "settings", json=True)
        rows = {r["name"]: r for r in out["settings"]}
        self.assertEqual(rows["models"]["value"], {"top": "fable", "standard": "sonnet"})
        self.assertFalse(rows["models"]["default"])
        self.assertTrue(rows["review_budget"]["pending"])
        self.assertEqual(rows["review_budget"]["asked"], 300)

    def test_the_session_status_line_names_them(self):
        payload = {"hook_event_name": "SessionStart", "cwd": self.root}
        hook = ["python3", os.path.join(HOOKS, "session_status.py")]
        _, out, raw, _ = run_hook(hook, payload, self.root)
        self.assertNotIn("models", raw)  # the defaults say nothing
        scaffold(self.root, "models", "standard=session")
        scaffold(self.root, "review-budget", "300")
        _, out, raw, _ = run_hook(hook, payload, self.root)
        context = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("models top opus, standard session", context)
        self.assertIn("review budget 120 s (300 s asked, not yet accepted)", context)


if __name__ == "__main__":
    unittest.main()
