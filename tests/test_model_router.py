"""hooks/model_router.py: subagent dispatches name a model, haiku only for an Explore lookup, and fable needs the user's opt-in."""
import json
import os
import unittest

from helpers import HOOKS, ProjectTestCase, run_hook

HOOK = ["python3", os.path.join(HOOKS, "model_router.py")]


class ModelRouterTest(ProjectTestCase):
    def setUp(self):
        super().setUp()
        self.write(".sdlc/login/state.md", "# login\nStatus: active\nProcess: 3\nTrack: M\nRisk: low\nTop model: opus\n")

    def dispatch(self, **tool_input):
        payload = {"hook_event_name": "PreToolUse", "cwd": self.root, "tool_name": "Agent",
                   "tool_input": {"description": "Review task 1", "prompt": "...", **tool_input}}
        code, out, raw, err = run_hook(HOOK, payload, self.root)
        self.assertEqual(code, 0, err)
        return out

    def test_dispatch_naming_a_tier_goes_ahead(self):
        self.assertIsNone(self.dispatch(subagent_type="sdlc:code-reviewer", model="opus"))

    def test_fable_without_the_users_opt_in_is_denied(self):
        out = self.dispatch(subagent_type="general-purpose", model="fable")
        decision = out["hookSpecificOutput"]
        self.assertEqual(decision["permissionDecision"], "deny")
        self.assertIn("Top model: fable", decision["permissionDecisionReason"])

    def test_haiku_is_denied(self):
        out = self.dispatch(subagent_type="general-purpose", model="haiku")
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn("sonnet", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_every_review_runs_on_opus_at_every_size(self):
        # 2.0: each review the agent recommends runs once, fresh, on the top tier, whatever the track
        self.write(".sdlc/login/state.md", "# login\nStatus: active\nProcess: 3\nTrack: S\nRisk: low\nTop model: opus\n")
        for agent in ("sdlc:ui-reviewer", "sdlc:qa-tester", "sdlc:pr-test-analyzer", "sdlc:silent-failure-hunter"):
            self.assertEqual(self.dispatch(subagent_type=agent, model="sonnet")
                             ["hookSpecificOutput"]["permissionDecision"], "deny", agent)
        self.assertIsNone(self.dispatch(subagent_type="sdlc:ui-reviewer", model="opus"))

    def test_a_code_reviewer_runs_on_opus_on_every_track_and_risk(self):
        # The user's decision: the review stays on the top tier, M at risk low included (the checker is a code-reviewer)
        out = self.dispatch(subagent_type="sdlc:code-reviewer", model="sonnet")
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIsNone(self.dispatch(subagent_type="general-purpose", model="sonnet"))  # the maker keeps its tier

    def test_impeccable_agents_pass_without_model(self):
        # impeccable spawns its own agents with no model (their frontmatter says `model: inherit`)
        for agent in ("impeccable-documenter", "impeccable:impeccable-asset-producer"):
            self.assertIsNone(self.dispatch(subagent_type=agent), agent)
        self.assertEqual(self.dispatch(subagent_type="general-purpose")
                         ["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_dispatch_without_a_model_is_denied(self):
        out = self.dispatch(subagent_type="general-purpose")
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn("name the subagent's model", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_an_sdlc_agent_whose_frontmatter_names_its_tier_needs_no_model(self):
        # agents/code-reviewer.md says `model: opus`, which Claude Code runs it on: no second dispatch to name it
        self.assertIsNone(self.dispatch(subagent_type="sdlc:code-reviewer"))
        # only this plugin's own file counts: a bare name or another plugin's agent of that name still names one
        for agent in ("code-reviewer", "other:code-reviewer"):
            self.assertEqual(self.dispatch(subagent_type=agent)["hookSpecificOutput"]["permissionDecision"], "deny")
        # a declared model below a raised floor is still below it
        self.write(".sdlc/config.json", json.dumps({"models": {"top": "fable"}}))
        self.assertEqual(self.dispatch(subagent_type="sdlc:code-reviewer")
                         ["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_a_review_agent_without_a_model_is_told_to_use_opus(self):
        # One refusal names the only model it takes, so the agent's next dispatch goes through
        out = self.dispatch(subagent_type="sdlc:ui-reviewer")
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        reason = out["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("ui-reviewer", reason)
        self.assertIn("model: opus", reason)

    def test_active_feature_in_the_new_layout_is_seen(self):
        os.remove(self.path(".sdlc/login/state.md"))
        self.write(".sdlc/config.json", json.dumps({"docs_dir": "docs/sdlc"}))
        self.write(".sdlc/state/login.md", "# login\nStatus: active\nProcess: 3\nTrack: M\nRisk: low\nTop model: opus\n")
        out = self.dispatch(subagent_type="sdlc:ui-reviewer")
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_fable_with_the_users_opt_in_goes_ahead(self):
        self.write(".sdlc/login/state.md", "# login\nStatus: active\nProcess: 3\nTrack: M\nRisk: low\nTop model: fable\n")
        self.assertIsNone(self.dispatch(subagent_type="sdlc:code-reviewer", model="fable"))

    def test_forks_are_exempt(self):
        self.assertIsNone(self.dispatch(subagent_type="fork"))

    def test_dispatches_are_logged_with_the_stage(self):
        self.write(".sdlc/login/state.md", "# login\nStatus: active\nProcess: 3\nRisk: low\nCurrent: Stage 3 – Review\n")
        self.dispatch(subagent_type="general-purpose", model="sonnet", description="verify round 1")
        with open(self.path(".sdlc/.work/dispatches.jsonl"), encoding="utf-8") as f:
            entry = json.loads(f.read().splitlines()[-1])
        self.assertEqual((entry["stages"], entry["agent"], entry["model"]), (["Stage 3 – Review"], "general-purpose", "sonnet"))

    # ADR 0040: config `models` sets each tier
    def models(self, accept=True, **tiers):
        self.write_config(accept=accept, models=tiers)

    def denied(self, **tool_input):
        out = self.dispatch(**tool_input)
        return out and out["hookSpecificOutput"]["permissionDecision"] == "deny"

    def test_read_only_agents_need_no_model(self):
        # An omitted model inherits the session's: the strongest at hand for a search
        for agent in ("Explore", "Plan", "sdlc:code-explorer", "claude-code-guide"):
            self.assertIsNone(self.dispatch(subagent_type=agent), agent)
        self.assertTrue(self.denied(subagent_type="general-purpose"))  # an agent that writes still names one

    def test_haiku_is_for_an_explore_lookup_only(self):
        # ADR 0042: a simple lookup may run on haiku; everything that judges, plans or writes never does
        for model in ("haiku", "claude-haiku-5-5"):
            self.assertIsNone(self.dispatch(subagent_type="Explore", model=model), model)
        for agent in ("Plan", "sdlc:code-explorer", "claude-code-guide", "general-purpose", "sdlc:builder",
                      "sdlc:code-reviewer", "other:Explore"):
            self.assertTrue(self.denied(subagent_type=agent, model="haiku"), agent)
        self.models(standard="session")
        self.assertIsNone(self.dispatch(subagent_type="Explore", model="haiku"))
        self.models(standard="opus")  # a floor the user raised holds for lookups too
        self.assertTrue(self.denied(subagent_type="Explore", model="haiku"))

    def test_the_fable_denial_names_a_command_that_works(self):
        reason = self.dispatch(subagent_type="general-purpose", model="fable")["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("models top=fable", reason)

    def test_top_fable_in_config_allows_fable_and_raises_the_review_floor(self):
        self.models(top="fable")
        self.assertIsNone(self.dispatch(subagent_type="sdlc:code-reviewer", model="fable"))  # no state opt-in needed
        out = self.dispatch(subagent_type="sdlc:code-reviewer", model="opus")
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn("top tier (fable)", out["hookSpecificOutput"]["permissionDecisionReason"])
        out = self.dispatch(subagent_type="sdlc:ui-reviewer")
        self.assertIn("model: fable", out["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertIsNone(self.dispatch(subagent_type="general-purpose", model="sonnet"))  # standard keeps sonnet

    def test_session_tier_dispatches_without_a_model(self):
        self.models(top="session", standard="session")
        self.assertIsNone(self.dispatch(subagent_type="sdlc:code-reviewer"))
        self.assertIsNone(self.dispatch(subagent_type="sdlc:builder"))
        self.assertTrue(self.denied(subagent_type="sdlc:code-reviewer", model="sonnet"))  # a named model keeps the floor
        out = self.dispatch(subagent_type="sdlc:code-reviewer", model="fable")  # session isn't a fable opt-in
        self.assertIn("without a model", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_a_session_top_tier_counts_only_once_accepted(self):
        # #199 review: `session` can put reviews below opus, so it waits for the user's reply like a longer budget
        self.models(top="session", accept=False)
        out = self.dispatch(subagent_type="sdlc:ui-reviewer")
        self.assertIn("model: opus", out["hookSpecificOutput"]["permissionDecisionReason"])  # the accepted top holds
        self.models(top="session")
        self.assertIsNone(self.dispatch(subagent_type="sdlc:code-reviewer"))
        self.models(top="fable", accept=False)  # a named model only raises the floor: at once
        self.assertTrue(self.denied(subagent_type="sdlc:code-reviewer", model="opus"))

    def test_standard_opus_raises_the_build_floor(self):
        self.models(standard="opus")
        self.assertTrue(self.denied(subagent_type="sdlc:builder", model="sonnet"))
        self.assertIsNone(self.dispatch(subagent_type="sdlc:builder", model="opus"))
        self.assertIsNone(self.dispatch(subagent_type="sdlc:builder", model="claude-opus-5-5"))  # a full ID counts

    def test_an_unknown_models_value_keeps_the_defaults(self):
        self.models(top="haiku", standard="gpt")
        self.assertTrue(self.denied(subagent_type="sdlc:code-reviewer", model="sonnet"))
        self.assertTrue(self.denied(subagent_type="general-purpose", model="fable"))
        self.assertTrue(self.denied(subagent_type="general-purpose", model="claude-haiku-5-5"))

    def test_no_active_feature_is_silent(self):
        self.write(".sdlc/login/state.md", "# login\nStatus: done\n")
        self.assertIsNone(self.dispatch(subagent_type="sdlc:code-reviewer"))


if __name__ == "__main__":
    unittest.main()
