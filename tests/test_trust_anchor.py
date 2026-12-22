"""hooks/trust_anchor.py: changes to what verification trusts are shown to the user, not made silently."""
import json
import os
import subprocess
import sys
import unittest
from datetime import datetime, timezone

from helpers import HOOKS, anchor_asks, anchor_reply, PLUGIN_ROOT, ProjectTestCase, ask_user_question, run_hook

sys.path.insert(0, HOOKS)
import verify_freshness as vf  # noqa: E402  (the tree the hook computes)

HOOK = ["python3", os.path.join(HOOKS, "trust_anchor.py")]
FRESHNESS = ["python3", os.path.join(HOOKS, "verify_freshness.py")]
STATE = "# login\nStatus: active\nProcess: 3\nTrack: {track}\nRisk: {risk}\nTop model: opus\nBase: {base}\nCurrent: Stage {stage}\n"
BASELINE = "# Known failures baseline\n\n## Failing tests\n\n| Package | Test | Failure | Since |\n|---|---|---|---|\n{rows}\n## Lint\n"


class TrustAnchorTest(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.git = ["git", "-C", self.root, "-c", "user.email=t@t", "-c", "user.name=t"]
        self.write(".gitignore", ".sdlc/.work/\n")
        self.write("src/login.ts", "export const a = 1\n")
        self.write(".sdlc/baseline.md", BASELINE.format(rows="| api | t › old | boom | abc |\n"))
        subprocess.run(self.git + ["init", "-q"], check=True)
        subprocess.run(self.git + ["add", "-A"], check=True)
        subprocess.run(self.git + ["commit", "-q", "-m", "init"], check=True)
        self.base = subprocess.run(self.git + ["rev-parse", "--short", "HEAD"], capture_output=True,
                                   encoding="utf-8").stdout.strip()

    def state(self, stage=2, risk="high", flow=None, track="M"):
        self.write(".sdlc/login/state.md",
                   STATE.format(track=track, risk=risk, base=self.base, stage=stage) + (f"Flow: {flow}\n" if flow else ""))

    def full_run(self):
        run_hook(FRESHNESS, {"hook_event_name": "PostToolUse", "cwd": self.root, "tool_name": "Bash",
                             "tool_input": {"command": "npm test"}, "tool_response": {}}, self.root)

    def verify_run(self):
        """A passing verify.py run as Build leaves it: verify.json, then the freshness hook sees the command."""
        tree = vf.worktree_tree(self.root)
        self.write(".sdlc/.work/verify.json", json.dumps({"feature": "login", "last": {"tree": tree, "result": "pass"}}))
        verify = os.path.join(PLUGIN_ROOT, "scripts", "verify.py")
        run_hook(FRESHNESS, {"hook_event_name": "PostToolUse", "cwd": self.root, "tool_name": "Bash",
                             "tool_input": {"command": f'python3 "{verify}"'}, "tool_response": {}}, self.root)

    def stop(self, hook=HOOK, active=False):
        code, out, raw, err = run_hook(hook, {"hook_event_name": "Stop", "cwd": self.root, "stop_hook_active": active},
                                       self.root)
        self.assertEqual(code, 0, err)
        return out

    def prompt(self):
        """The user's reply: the prompt that carries a notice to the agent, then the one that accepts it."""
        anchor_reply(self.root)

    def record(self):
        with open(self.path(".sdlc/.work/trust-anchor.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_lowering_risk_reaches_the_user_once_and_a_prompt_accepts_it(self):
        self.state(risk="high")
        self.assertIsNone(self.stop())
        self.state(risk="low")
        out = self.stop()
        self.assertNotIn("decision", out)  # never a block: Claude Code would label it "Stop hook reported a problem"
        self.assertTrue(anchor_asks(out), out)
        self.assertIn("Risk: high → low", out["systemMessage"])
        self.assertIsNone(self.stop())  # said once
        # The next prompt carries it to the agent, which asks; that prompt accepts nothing
        _, out, raw, _ = run_hook(HOOK, {"hook_event_name": "UserPromptSubmit", "cwd": self.root, "prompt": "go"},
                                  self.root)
        context = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Risk: high → low", context)
        self.assertIn("AskUserQuestion", context)
        self.assertIn("--autopilot session no one can answer", context)  # a headless run says it, never asks
        self.assertTrue(self.record()["login"]["notices"])
        self.assertIsNone(self.stop())
        self.prompt()  # the reply after it accepts
        self.assertEqual(self.record()["login"]["notices"], [])
        self.assertIsNone(self.stop())

    def test_a_headless_queue_session_still_blocks_once_so_the_agent_records_it(self):
        # autopilot.py --queue sets SDLC_AUTOPILOT: no one sees the label and no prompt follows (CLP-FR-008)
        self.state(risk="high")
        self.stop()
        self.state(risk="low")
        payload = {"hook_event_name": "Stop", "cwd": self.root, "stop_hook_active": False}
        _, out, raw, _ = run_hook(HOOK, payload, self.root, {"SDLC_AUTOPILOT": "1"})
        self.assertEqual(out["decision"], "block", raw)
        self.assertIn("--autopilot session no one can answer", out["reason"])
        _, out, raw, _ = run_hook(HOOK, dict(payload, stop_hook_active=True), self.root, {"SDLC_AUTOPILOT": "1"})
        self.assertIsNone(out, raw)  # once

    def ask(self, header="Trust anchor", answer="Accept", record=True, use_id="toolu_1"):
        """An AskUserQuestion round trip: user_answer.py sees the call (unless `record` is off), then this hook sees
        the answer. (An answer the agent filled in is denied by user_answer.py itself: test_user_answer.)"""
        ask_user_question(self.root, "trust_anchor.py", [("Accept the change?", answer)], header, ["Accept", "Undo it"],
                          use_id, record=record)

    def test_the_users_answer_to_the_trust_anchor_question_accepts_a_notice(self):
        self.state(risk="high")
        self.stop()
        self.state(risk="low")
        self.assertTrue(anchor_asks(self.stop()))
        run_hook(HOOK, {"hook_event_name": "UserPromptSubmit", "cwd": self.root, "prompt": "go"}, self.root)
        self.ask(header="Color")  # an answer to another question accepts nothing
        self.ask(record=False, use_id="toolu_unseen")  # nor one user_answer.py never saw asked
        with open(self.path(".sdlc/.work/trust-anchor.json"), encoding="utf-8") as f:
            self.assertTrue(json.load(f)["login"]["notices"])  # both left the notice open
        self.ask()
        with open(self.path(".sdlc/.work/trust-anchor.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["login"]["notices"], [])  # accepted: the new values are the anchor
        self.assertIsNone(self.stop())

    def test_a_stricter_track_or_risk_needs_no_second_word_but_moving_back_does(self):
        # The user approved the bigger track already: shown, but blocking would ask them again
        self.state(risk="low", track="M")
        self.stop()
        self.state(risk="high", track="L")
        out = self.stop()
        self.assertNotIn("decision", out)
        self.assertIn("Track: M → L", out["systemMessage"])
        self.state(risk="high", track="M")
        self.assertIn("Track: L → M", self.stop()["systemMessage"])

    def test_removing_an_active_features_state_is_a_notice(self):
        self.state()
        self.stop()
        os.remove(self.path(".sdlc/login/state.md"))
        self.assertIn("state.md was removed while active", self.stop()["systemMessage"])

    def test_a_new_baseline_failure_is_a_notice(self):
        self.state()
        self.stop()
        self.write(".sdlc/baseline.md", BASELINE.format(rows="| api | t › old | boom | abc |\n| api | t › new | x | def |\n"))
        self.assertIn("didn't at Base: api | t › new", self.stop()["systemMessage"])

    def test_a_new_baseline_failure_is_a_notice_below_the_git_top_level(self):
        web = os.path.join(self.root, "apps", "web")
        os.makedirs(os.path.join(web, ".sdlc", "login"))
        rows = "| api | t › old | boom | abc |\n| api | t › mid | boom | abc |\n"  # mid: only apps/web's Base has it
        for rel, text in ((".sdlc/config.json", '{"commands": {"test": "npm test"}}'),
                          (".sdlc/baseline.md", BASELINE.format(rows=rows))):
            with open(os.path.join(web, rel), "w", encoding="utf-8") as f:
                f.write(text)
        subprocess.run(self.git + ["add", "-A"], check=True)
        subprocess.run(self.git + ["commit", "-q", "-m", "web"], check=True)
        base = subprocess.run(self.git + ["rev-parse", "--short", "HEAD"], capture_output=True,
                              encoding="utf-8").stdout.strip()
        with open(os.path.join(web, ".sdlc", "login", "state.md"), "w", encoding="utf-8") as f:
            f.write(STATE.format(track="M", risk="high", base=base, stage=2))
        stop = lambda: run_hook(HOOK, {"hook_event_name": "Stop", "cwd": web, "stop_hook_active": False}, web)[1]
        stop()
        with open(os.path.join(web, ".sdlc", "baseline.md"), "w", encoding="utf-8") as f:
            f.write(BASELINE.format(rows=rows + "| api | t › new | x | def |\n"))
        self.assertIn("didn't at Base: api | t › new", (stop() or {}).get("systemMessage", ""))  # Base read from apps/web

    def test_leaving_stage_3_with_code_changed_since_the_last_full_run(self):
        self.state(stage=3)
        self.stop()
        self.full_run()
        self.write("src/login.ts", "export const a = 2\n")  # a shell edit, then straight on to Stage 4
        self.state(stage=4)
        out = self.stop()
        self.assertIn("left Stage 3", out["systemMessage"])
        self.assertIn("src/login.ts", out["systemMessage"])


    def test_leaving_review_needs_a_passing_full_run_at_every_size(self):
        # 2.0: no verifier or checker round; at every size the passing full run on the current code is the evidence
        for n, track in enumerate(("S", "M", "L"), start=2):
            self.state(stage=2, risk="low", track=track)
            self.stop()
            self.prompt()
            self.write("src/login.ts", f"export const a = {n}\n")
            self.state(stage=3, risk="low", track=track)
            self.full_run()
            self.state(stage=4, risk="low", track=track)
            self.assertIsNone(self.stop(), track)
        self.write(".sdlc/login/state.md", STATE.format(track="L", risk="low", base=self.base, stage=4)
                   .replace("Process: 3\n", "Process: 1\n"))
        self.assertIn("Process", self.stop()["systemMessage"])  # the 2.0 marker changed under the hook

    def failing_run(self):
        run_hook(FRESHNESS, {"hook_event_name": "PostToolUseFailure", "cwd": self.root, "tool_name": "Bash",
                             "tool_input": {"command": "npm test"}, "error": "Exit code 1"}, self.root)

    def test_leaving_review_after_a_failing_full_run_is_a_notice(self):
        # 2026-12-22 audit: the last full run in Review failed, the feature moved to Ship, and nothing was said
        self.state(stage=2, risk="low", track="M")
        self.stop()
        self.write("src/login.ts", "export const a = 2\n")
        self.state(stage=3, risk="low", track="M")
        self.failing_run()
        self.assertIsNone(self.stop())  # still in Review: nothing to say yet
        self.state(stage=4, risk="low", track="M")
        out = self.stop()
        self.assertTrue(anchor_asks(out), out)
        self.assertIn("the last full test run failed", out["systemMessage"])

    def test_a_waived_baseline_failure_leaves_review_without_a_notice(self):
        self.state(stage=2, risk="low", track="M")
        self.stop()
        self.write("src/login.ts", "export const a = 2\n")
        self.state(stage=3, risk="low", track="M")
        self.failing_run()
        self.stop()
        self.write(".sdlc/login/state.md", STATE.format(track="M", risk="low", base=self.base, stage=4) +
                   "\n## Gate log\n- 2026-12-22 Stage 4: baseline failures waived (listed in .sdlc/baseline.md): t1\n")
        self.assertIsNone(self.stop())

    def done_state(self, name="login"):
        self.write(f".sdlc/{name}/state.md", STATE.format(track="S", risk="low", base=self.base, stage=4)
                   .replace("# login", f"# {name}").replace("Status: active", "Status: done"))

    def test_a_feature_begun_and_finished_between_two_stops_is_checked_once(self):
        # 2026-12-22 audit: a feature created and finished inside one turn was never seen active, so never checked
        self.done_state("old")  # finished before the anchor's first Stop: history, not a notice
        self.assertIsNone(self.stop())
        self.write("src/login.ts", "export const a = 2\n")
        self.done_state()  # begun and finished since: no full run of this code
        out = self.stop()
        self.assertTrue(anchor_asks(out), out)
        self.assertIn("login: begun and finished since the last stop without a passing full test run",
                      out["systemMessage"])
        self.assertNotIn("old:", out["systemMessage"])
        self.assertIsNone(self.stop())  # said once

    def test_a_feature_finished_in_one_turn_with_its_full_run_is_silent(self):
        self.assertIsNone(self.stop())
        self.state(stage=2, risk="low", track="S")
        self.write("src/login.ts", "export const a = 2\n")
        self.verify_run()  # S never enters Review: Build's verify.py run is its full run
        self.done_state()
        self.assertIsNone(self.stop())

    def test_an_s_fix_proven_by_a_fresh_full_run_passes_stage_3_without_a_verifier(self):
        self.state(stage=2, risk="low", track="S")
        self.stop()
        self.write("src/login.ts", "export const a = 2\n")  # the fix, then the full suite in the session
        self.state(stage=3, risk="low", track="S")
        self.full_run()
        self.state(stage=4, risk="low", track="S")
        self.assertIsNone(self.stop())
        self.state(stage=2, risk="low", track="S")  # a second fix, edited after its last full run
        self.stop()
        self.state(stage=3, risk="low", track="S")
        self.full_run()
        self.write("src/login.ts", "export const a = 3\n")
        self.state(stage=4, risk="low", track="S")
        self.assertIn("without Stage 3", self.stop()["systemMessage"])

    def dispatch(self, agent):
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with open(self.path(".sdlc/.work/dispatches.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"time": now, "agent": agent, "stages": ["Stage 3"], "denied": False}) + "\n")

    def test_a_review_fail_verdict_blocks_ship_unless_waived(self):
        # Under the relay only the checker judges: its report's VERDICT line, not the maker's DONE, decides the round
        self.state(stage=2, risk="low")
        self.stop()
        self.write("src/login.ts", "export const a = 4\n")
        self.state(stage=3, risk="low")
        self.full_run()
        self.dispatch("sdlc:code-reviewer")
        self.write(".sdlc/.work/findings/login/code-reviewer-r1.md", "H1 lock token not re-checked\n\nVERDICT: FAIL — 1 high: H1\n")
        self.state(stage=4, risk="low")
        self.assertIn("review's verdict is FAIL", self.stop()["systemMessage"])
        self.prompt()
        self.write(".sdlc/.work/findings/login/code-reviewer-r2.md", "none\n\nVERDICT: PASS\n")  # the fix, re-checked
        self.state(stage=3, risk="low")
        self.stop()
        self.dispatch("sdlc:code-reviewer")
        self.state(stage=4, risk="low")
        self.assertIsNone(self.stop())

    def test_a_round_cap_fail_the_user_waived_goes_to_ship_without_a_notice(self):
        self.state(stage=3, risk="low")
        self.write(".sdlc/.work/findings/login/code-reviewer-r3.md", "R3-1 comment wording\n\nVERDICT: FAIL — 1 high: R3-1\n")
        self.stop()
        self.prompt()
        self.state(stage=4, risk="low")
        self.assertIn("review's verdict is FAIL", self.stop()["systemMessage"])  # no waiver: still a notice
        self.prompt()
        self.state(stage=3, risk="low")
        self.stop()
        self.write(".sdlc/login/state.md", STATE.format(track="M", risk="low", base=self.base, stage=4)
                   + "\n## Deviations\n- 2026-10-27 waived round 3: R3-1, the user's call\n")
        self.assertIsNone(self.stop())

    def test_ships_own_status_done_is_not_a_notice(self):
        # Ship advances to 4 and sets Status done in one turn: the last Stop saw Stage 3
        self.state(stage=3, risk="low")
        self.stop()
        self.write(".sdlc/login/state.md", STATE.format(track="M", risk="low", base=self.base, stage=4)
                   .replace("Status: active", "Status: done"))
        self.assertIsNone(self.stop())

    def test_a_criterion_changed_in_the_turn_that_finishes_is_still_a_notice(self):
        # Stops are samples: Review edits a criterion, then Ship finishes before the next Stop (smoke test 3.20.0 G3)
        change = "# Change\n\n## Acceptance criteria\n\n- **AC-001** login works\n"
        self.write("docs/sdlc/changes/login.md", change)
        self.write(".sdlc/config.json", json.dumps({"docs_dir": "docs/sdlc"}))
        self.write(".sdlc/state/login.md", STATE.format(track="M", risk="low", base=self.base, stage=3))
        self.full_run()
        self.stop()  # docs_dir differs from Base here: accepted, so only the criterion is left to show
        self.prompt()
        self.assertIsNone(self.stop())
        self.write("docs/sdlc/changes/login.md", change.replace("works", "sometimes works"))
        self.write(".sdlc/state/login.md", STATE.format(track="M", risk="low", base=self.base, stage=4)
                   .replace("Status: active", "Status: done"))
        out = self.stop()
        self.assertTrue(anchor_asks(out), out)
        self.assertIn("criteria or tests changed", out["systemMessage"])
        self.prompt()  # accepted: a finished feature isn't checked again
        self.assertIsNone(self.stop())

    def test_review_writing_its_section_of_change_md_is_not_a_notice_but_editing_a_criterion_is(self):
        change = "# Change\n\n## Acceptance criteria\n\n- **AC-001** login works\n"
        self.write("docs/sdlc/changes/login.md", change)
        self.write(".sdlc/config.json", json.dumps({"docs_dir": "docs/sdlc"}))
        self.write(".sdlc/state/login.md", STATE.format(track="M", risk="low", base=self.base, stage=3))
        self.stop()
        self.write("docs/sdlc/changes/login.md", change + "\n## Review\n\n- code, low: PASS\n")
        self.assertIsNone(self.stop())
        self.write("docs/sdlc/changes/login.md", change.replace("works", "sometimes works"))
        self.assertIn("criteria or tests changed", self.stop()["systemMessage"])

    CHANGE = ("# Change\n\n## Why\n\nLogin.\n\n## Decisions\n\n- cookie session\n\n## Acceptance criteria\n\n"
              "- **AC-001** login works\n\n## Acceptance tests\n\n| AC | Test | Run |\n|---|---|---|\n"
              "| AC-001 | t/login.test.ts › logs in | npm test |\n\n## Must never break\n\n- existing sessions\n\n"
              "## Out of scope\n\n- SSO\n")

    def in_review(self, change=None):
        self.write("docs/sdlc/changes/login.md", change or self.CHANGE)
        self.write(".sdlc/config.json", json.dumps({"docs_dir": "docs/sdlc"}))
        self.write(".sdlc/state/login.md", STATE.format(track="M", risk="low", base=self.base, stage=3))
        self.stop()  # docs_dir differs from Base here: accepted, so only the change file is left to show
        self.prompt()
        self.assertIsNone(self.stop())

    def edit_change(self, old, new):
        path = os.path.join(self.root, "docs/sdlc/changes/login.md")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn(old, text)
        self.write("docs/sdlc/changes/login.md", text.replace(old, new, 1))

    def test_editing_the_change_files_prose_in_review_is_not_a_notice(self):
        self.in_review()
        self.edit_change("- cookie session\n", "- cookie session, rotated on login (round 1 fix)\n")
        self.edit_change("Login.\n", "Login, with the review's reason.\n")
        self.edit_change("- SSO\n", "- SSO\n- rate limiting: a ticket from round 1\n")
        self.assertIsNone(self.stop())

    def test_adding_an_ac_with_its_test_row_is_shown_as_stricter(self):
        self.in_review()
        self.edit_change("- **AC-001** login works\n", "- **AC-001** login works\n- **AC-002** logout works\n")
        self.edit_change("| AC-001 | t/login.test.ts › logs in | npm test |\n",
                         "| AC-001 | t/login.test.ts › logs in | npm test |\n"
                         "| AC-002 | t/login.test.ts › logs out | npm test |\n")
        self.edit_change("- existing sessions\n", "- existing sessions\n- the remember-me cookie\n")
        out = self.stop()
        self.assertNotIn("decision", out)
        self.assertIn("Stricter process", out["systemMessage"])
        self.assertIn("nothing removed or reworded", out["systemMessage"])
        self.assertIsNone(self.stop())
        # the addition is the new anchor: taking it out again is a notice
        self.edit_change("- **AC-002** logout works\n", "")
        self.assertTrue(anchor_asks(self.stop()))

    def test_rewording_removing_or_loosening_what_verify_reads_is_still_a_notice(self):
        cases = [
            ("- **AC-001** login works\n", "- **AC-001** login mostly works\n"),  # reworded AC
            ("- **AC-001** login works\n", "- **AC-001** login works\n  (best effort)\n"),  # amended AC
            ("| AC-001 | t/login.test.ts › logs in | npm test |\n", ""),  # a test row removed
            # verify takes an AC's last row: a second row for AC-001 replaces its test
            ("| AC-001 | t/login.test.ts › logs in | npm test |\n",
             "| AC-001 | t/login.test.ts › logs in | npm test |\n| AC-001 | manual | eyeballed |\n"),
            # a new AC whose only row is a departure sets a recorded test aside
            ("| AC-001 | t/login.test.ts › logs in | npm test |\n",
             "| AC-001 | t/login.test.ts › logs in | npm test |\n| AC-002 | departure D-001 | acceptance/x |\n"),
            ("- existing sessions\n", ""),  # a must-never-break line dropped
            ("- SSO\n", "- SSO\n- FR-003: later\n"),  # a requirement set aside
        ]
        for old, new in cases:
            with self.subTest(new=new):
                self.in_review()
                self.edit_change(old, new)
                out = self.stop()
                self.assertTrue(anchor_asks(out), out)
                self.assertIn("criteria or tests changed", out["systemMessage"])
                self.prompt()

    def test_an_anchor_from_before_the_criteria_model_carries_over_without_a_notice(self):
        import hashlib  # noqa: PLC0415
        self.in_review()
        path = os.path.join(self.root, ".sdlc/.work/trust-anchor.json")
        with open(path, encoding="utf-8") as f:
            record = json.load(f)
        old = hashlib.sha256(self.CHANGE.rstrip().encode("utf-8")).hexdigest()  # what 3.31.3 stored
        for key in ("spec_model", "spec_model_seen"):
            record["login"].pop(key, None)
        record["login"]["spec"] = record["login"]["spec_seen"] = old
        self.write(".sdlc/.work/trust-anchor.json", json.dumps(record))
        self.assertIsNone(self.stop())
        self.edit_change("- **AC-001** login works\n", "- **AC-001** login mostly works\n")
        self.assertTrue(anchor_asks(self.stop()))

    def test_only_checker_reports_carry_a_verdict(self):
        # The relay's diff facts and Define's explorer reports share the folder and have no VERDICT line
        self.state(stage=2, risk="low")
        self.stop()
        self.write("src/login.ts", "export const a = 4\n")
        self.state(stage=3, risk="low")
        self.full_run()
        self.dispatch("sdlc:code-reviewer")
        self.write(".sdlc/.work/findings/login/diff-r1.md", "| file | lines |\n")
        self.write(".sdlc/.work/findings/login/code-explorer-r1.md", "entry points\n")
        self.write(".sdlc/.work/findings/login/code-reviewer-r1.md", "none\n\nVERDICT: PASS\n")
        self.state(stage=4, risk="low")
        self.assertIsNone(self.stop())

    def test_a_base_without_a_config_takes_the_config_as_first_seen(self):
        # 3.18.0 smoke test F: a feature started before setup's config was committed (Base: has no config.json)
        self.write(".sdlc/config.json", json.dumps({"commands": {"test": "npm test"}, "docs_dir": "docs/sdlc"}))
        self.write(".sdlc/state/login.md", STATE.format(track="M", risk="high", base=self.base, stage=2))
        self.assertIsNone(self.stop())  # the config as first seen is the anchor: nothing to accept
        self.assertIsNone(self.stop())
        self.write(".sdlc/config.json", json.dumps({"commands": {"test": "true"}, "docs_dir": "docs/sdlc"}))
        out = self.stop()  # a change after that is still a notice
        self.assertTrue(anchor_asks(out), out)
        self.assertIn("differ from Base", out["systemMessage"])
        self.prompt()
        self.assertIsNone(self.stop())

    def test_hand_edited_verify_record_is_a_notice(self):
        self.state(stage=3)
        self.write(".sdlc/.work/verify-freshness.json",
                   json.dumps({"feature": "login", "verify": {"last": {"tree": "abc", "result": "fail"}}}))
        self.write(".sdlc/.work/verify.json", json.dumps({"feature": "login", "last": {"tree": "abc", "result": "pass"}}))
        self.assertIn("verify records disagree", self.stop()["systemMessage"])
        self.prompt()
        self.write(".sdlc/.work/verify.json", "[]")  # malformed or deleted while the hook holds a run: still a notice
        self.assertIn("verify records disagree", self.stop()["systemMessage"])



class WorkFolderTest(ProjectTestCase):
    def test_the_first_record_in_a_new_work_folder_is_never_committed(self):
        # 3.15.0 smoke test G: setup's first commit took .sdlc/.work/trust-anchor.json, before its gitignore step
        import sys
        sys.path.insert(0, HOOKS)
        import sdlc_scopes
        subprocess.run(["git", "init", "-q", self.root], check=True)
        self.write(".sdlc/config.json", "{}")
        self.assertTrue(sdlc_scopes.write_record(self.root, ".sdlc/.work/trust-anchor.json", {}))
        status = subprocess.run(["git", "-C", self.root, "status", "--porcelain", "--untracked-files=all"],
                                capture_output=True, encoding="utf-8").stdout
        self.assertNotIn(".work", status)
        self.assertIn(".sdlc/config.json", status)
        # a folder that already exists ignores itself too (an app repo's .sdlc/.work: AC-007 of
        # 2026-11-29-l-code-health-round-2); an existing .gitignore there is kept as it is
        os.remove(self.path(".sdlc/.work/.gitignore"))
        sdlc_scopes.write_record(self.root, ".sdlc/.work/other.json", {})
        self.assertTrue(os.path.exists(self.path(".sdlc/.work/.gitignore")))
        self.write(".sdlc/.work/.gitignore", "own\n")
        sdlc_scopes.write_record(self.root, ".sdlc/.work/other.json", {})
        with open(self.path(".sdlc/.work/.gitignore"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "own\n")

if __name__ == "__main__":
    unittest.main()
