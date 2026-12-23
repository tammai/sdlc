#!/usr/bin/env python3
"""sdlc model router: checks every subagent dispatch's model while an .sdlc feature is active.

PreToolUse on Agent/Task. Each tier's model comes from config `models` (ADR 0040): `top` (default opus; fable or
session) for every review agent and team mode's analyst, `standard` (default sonnet; opus, fable or session) for the
rest. Denies, with the reason Claude sees:
  - no `model`, unless the sdlc agent's own frontmatter names one (code-reviewer: opus), which is then checked as if
    the dispatch named it, or the tier is `session` (the subagent then runs on the session's model) or the agent only reads
    (Explore, Plan, code-explorer, claude-code-guide: an omitted model inherits the session's, the strongest at hand)
  - `model: haiku`, except for Explore, a simple lookup, while the standard tier isn't raised (ADR 0042)
  - `model: fable` unless config names fable for a tier or every active state.md says `Top model: fable`
  - a model below its tier's floor: the tier's model when config names one, else its default (a review below opus
    on every track and risk: sdlc 2.0, each review runs once, fresh, on the top tier)
Forks are exempt: they always run on the session model. So are impeccable's own agents (impeccable-*), which it
spawns without a model (their frontmatter says `model: inherit`). Picking the tier for other work stays with
Model selection in sdlc:orchestrator; this only enforces its floor and ceiling.
No active feature, or any error: no output, the dispatch goes ahead; except, with config `team`, an analyst dispatch
(it runs before Define's state file exists): checked as if a feature were active, fable denied unless config names it.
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
# Agents that only read: an omitted model inherits the session's, so they need not name one
READ_ONLY = {"explore", "plan", "code-explorer", "claude-code-guide"}
LOOKUP = "explore"  # Claude Code's own search agent, the one dispatch haiku may run (ADR 0042)
TIERS = ("sonnet (cheap and standard), opus (top), or what config `models` names (/sdlc:setup models); "
         "see Model selection in sdlc:orchestrator")
DEFAULTS = {"top": "opus", "standard": "sonnet"}
RANK = {"sonnet": 1, "opus": 2, "fable": 3}


def active_states(root):
    return [text for _, text in sdlc_layout.active(root)]


def family(model):
    """sonnet, opus, fable or haiku for an alias or a full model ID (`claude-opus-5-5`), else None."""
    return next((f for f in ("fable", "opus", "sonnet", "haiku") if f in model), None)


def declared_model(subagent_type):
    """The `model:` an sdlc agent's own frontmatter names, which Claude Code runs it on when the dispatch names none
    (code-reviewer: opus); None for another plugin's agent, `inherit` or an unreadable file. Read from this plugin's
    agents/ folder, never the repo's, so a repo file can't lower a tier."""
    kind = str(subagent_type or "")
    name = kind[len("sdlc:"):] if kind.startswith("sdlc:") else ""
    if not re.fullmatch(r"[a-z0-9-]+", name):
        return None
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "agents", name + ".md")
    try:
        with open(path, encoding="utf-8") as f:
            head = f.read(4096)
    except OSError:
        return None
    m = re.match(r"---\s*\n(.*?)\n---", head, re.S)
    found = re.search(r"^model:\s*(\S+)\s*$", m.group(1), re.M) if m else None
    value = found.group(1).strip().lower() if found else ""
    return value if family(value) else None


def problem(tool_input, states, cfg=None):
    cfg = cfg or DEFAULTS
    agent = str(tool_input.get("subagent_type") or "").split(":")[-1]
    # fork runs on the parent's model; impeccable spawns its own agents with no model; web-fetch is the harness's
    # stand-in for a fetch tool and takes no model (#157)
    if agent in ("fork", "web-fetch") or agent.startswith("impeccable-"):
        return None
    tier = "top" if agent in ALWAYS_TOP else "standard"
    want = cfg.get(tier, DEFAULTS[tier])
    floor = want if want in RANK else DEFAULTS[tier]  # `session`: the router can't see the session's model
    model = str(tool_input.get("model") or "").strip().lower() or declared_model(tool_input.get("subagent_type"))
    if not model:
        if want == "session" or (tier == "standard" and agent.lower() in READ_ONLY):
            return None
        if tier == "top":  # name the one model it takes, so the next dispatch goes through
            return f"sdlc: name the subagent's model: {agent} runs on the top tier, so dispatch it with `model: {floor}`."
        return f"sdlc: name the subagent's model. Tiers: {TIERS}."
    fam = family(model)
    if fam == "haiku":
        if str(tool_input.get("subagent_type") or "").lower() == LOOKUP and floor == DEFAULTS["standard"]:
            return None
        return f"sdlc: haiku only runs an Explore lookup; use {floor} here. Tiers: {TIERS}."
    if fam == "fable" and "fable" not in cfg.values() and \
            not all(re.search(r"^Top model:\s*fable\b", s, re.M | re.I) for s in states):
        return ("sdlc: the top tier is opus; fable is used only when the user chooses it. If the user asked for "
                "fable, set `Top model: fable` in state.md first, or the user sets `/sdlc:setup models top=fable`"
                + (" (this repo's top tier is `session`: dispatch without a model to run on the session's)"
                   if cfg.get("top") == "session" else "") + ".")
    if RANK.get(fam, 0 if tier == "top" else RANK[floor]) < RANK[floor]:
        if tier == "top":
            return (f"sdlc: {agent} runs on the top tier ({floor}) on every track and risk: every review, and team "
                    "mode's analyst, stays on it" + (" (config `models`)." if floor != DEFAULTS["top"] else "."))
        return f"sdlc: this repo's standard tier is {floor} (config `models`): dispatch with `model: {floor}` or above."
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
        if sdlc_scopes.advisory_from(data.get("cwd") or root):  # advisory: nothing gates; free-drive notes a review
            import free_drive  # noqa: PLC0415
            free_drive.dispatch(data)
            return
        states = active_states(root)
        tool_input = data.get("tool_input") or {}
        cfg = sdlc_scopes.models(sdlc_scopes.gate_root(root) or root)
        reason = problem(tool_input, states, cfg) if states else None
        # Team mode's analyst runs before Define's state file exists: config `team` holds its tier then
        if not states and str(tool_input.get("subagent_type") or "").split(":")[-1] == "analyst" and \
                sdlc_scopes._config(sdlc_scopes.gate_root(root) or root).get("team") is True:
            reason = problem(tool_input, [""], cfg)  # no state names `Top model: fable`: only config allows fable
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
