#!/usr/bin/env python3
"""sdlc model router: checks every subagent dispatch's model while an .sdlc feature is active.

PreToolUse on Agent/Task. Denies, with the reason Claude sees:
  - no `model`                                   (an omitted model inherits the session's)
  - `model: haiku`                               (the cheap tier is sonnet)
  - `model: fable` unless every active state.md says `Top model: fable`
  - a review agent below opus, on every track and risk (sdlc 2.0: each review runs once, fresh, on the top tier),
    and team mode's analyst likewise
Forks are exempt: they always run on the session model. So are impeccable's own agents (impeccable-*), which it
spawns without a model (their frontmatter says `model: inherit`). Picking the tier for other work stays with
Model selection in sdlc:orchestrator; this only enforces its floor and ceiling.
No active feature, or any error: no output, the dispatch goes ahead; except, with config `team`, an analyst dispatch
(it runs before Define's state file exists): checked as if a feature were active, fable denied.
While a feature is active, every dispatch is logged to .sdlc/.work/dispatches.jsonl (time, the features' current
stage, agent, model, denied or not), so a gate can check which agent did a stage's work.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

import sdlc_layout  # sibling module: where feature state and sdlc documents live

# The user's decision: every review runs on the top tier, whatever the track
ALWAYS_TOP = {"code-reviewer", "feature-reviewer", "ui-reviewer", "qa-tester", "pr-test-analyzer",
              "silent-failure-hunter", "analyst"}  # team mode's analyst decides what gets built: top tier
TIERS = "sonnet (cheap and standard), opus (top); see Model selection in sdlc:orchestrator"


def active_states(root):
    return [text for _, text in sdlc_layout.active(root)]


def problem(tool_input, states):
    agent = str(tool_input.get("subagent_type") or "").split(":")[-1]
    # fork runs on the parent's model; impeccable spawns its own agents with no model; web-fetch is the harness's
    # stand-in for a fetch tool and takes no model (#157)
    if agent in ("fork", "web-fetch") or agent.startswith("impeccable-"):
        return None
    model = str(tool_input.get("model") or "").strip().lower()
    if not model:
        if agent in ALWAYS_TOP:  # name the one model it takes, so the next dispatch goes through
            return f"sdlc: name the subagent's model: {agent} runs on the top tier, so dispatch it with `model: opus`."
        return f"sdlc: name the subagent's model. Tiers: {TIERS}."
    if model == "haiku":
        return f"sdlc: no haiku dispatches; use sonnet for the cheap tier. Tiers: {TIERS}."
    if model == "fable" and not all(re.search(r"^Top model:\s*fable\b", s, re.M | re.I) for s in states):
        return ("sdlc: the top tier is opus; fable is used only when the user chooses it. "
                "If the user asked for fable, set `Top model: fable` in state.md first.")
    if agent in ALWAYS_TOP and model not in ("opus", "fable"):
        return (f"sdlc: {agent} runs on the top tier (opus) on every track and risk: every review, and team mode's "
                "analyst, stays on opus.")
    return None


def log(root, tool_input, states, reason):
    stages = [m.group(1).strip() for s in states for m in [re.search(r"^Current:\s*(.+)$", s, re.M)] if m]
    entry = {"time": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "stages": stages,
             "agent": tool_input.get("subagent_type") or "general-purpose", "model": tool_input.get("model"),
             "denied": bool(reason)}
    path = os.path.join(root, ".sdlc", ".work", "dispatches.jsonl")
    import sdlc_scopes  # noqa: PLC0415  (the folder ignores itself, whichever hook makes it)
    sdlc_scopes.ensure_work_dir(root)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def main():
    try:
        data = json.load(sys.stdin)
        if data.get("tool_name") not in ("Agent", "Task"):
            return
        import sdlc_scopes  # noqa: PLC0415
        root = sdlc_scopes.session_project(data.get("cwd")) or data.get("cwd") or os.getcwd()
        if sdlc_scopes.advisory_from(data.get("cwd") or root):  # advisory: nothing gates
            return
        states = active_states(root)
        tool_input = data.get("tool_input") or {}
        reason = problem(tool_input, states) if states else None
        # Team mode's analyst runs before Define's state file exists: config `team` holds its tier then
        if not states and str(tool_input.get("subagent_type") or "").split(":")[-1] == "analyst" and \
                sdlc_scopes._config(sdlc_scopes.gate_root(root) or root).get("team") is True:
            reason = problem(tool_input, [""])  # no state names `Top model: fable`: fable is denied
        if reason:
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }}))
        if states:
            try:  # a failed log write must never cost the deny above
                log(root, data.get("tool_input") or {}, states, reason)
            except OSError:
                pass
    except Exception:
        pass


if __name__ == "__main__":
    main()
    sys.exit(0)
