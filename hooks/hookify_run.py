"""One hookify event run, shared by the entry scripts (stop.py, userpromptsubmit.py, pretooluse.py): load the
event's rules, evaluate them against the hook input, attach the rules that couldn't load, print the result.

sdlc patch on hookify: the three scripts were copies of this sequence. A hook never blocks or speaks on its own
error, and always exits 0 (.claude/rules/hooks.md).
"""
import json
import os
import sys

# The plugin root holds core/ (the rule loader and engine)
PLUGIN_ROOT = os.environ.get('CLAUDE_PLUGIN_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PLUGIN_ROOT not in sys.path:
    sys.path.insert(0, PLUGIN_ROOT)


def evaluate(event, input_data, extra_root=None, guards_only=False, ask=None):
    """Print the rules' result for `event` (one JSON object, {} when nothing matched). `ask` is a question another
    PreToolUse guard has for the user: it stands unless a rule blocks."""
    from core.config_loader import attach_problems, load_rules
    from core.rule_engine import RuleEngine
    problems = []
    rules = load_rules(event=event, problems=problems, extra_root=extra_root, guards_only=guards_only)
    engine = RuleEngine()
    result = engine.evaluate_rules(rules, input_data)
    result = attach_problems(result, problems + engine.problems)
    spec = result.get("hookSpecificOutput") or {}
    if ask and spec.get("permissionDecision") != "deny":
        also = spec.get("permissionDecisionReason") if spec.get("permissionDecision") == "ask" else None
        result["hookSpecificOutput"] = dict(spec, hookEventName="PreToolUse", permissionDecision="ask",
                                            permissionDecisionReason="\n\n".join(filter(None, [ask, also])))
    print(json.dumps(result), file=sys.stdout)


def main(event):
    """A Stop or UserPromptSubmit hook: read the input, run `event`'s rules (none in an advisory repo), exit 0."""
    try:
        input_data = json.load(sys.stdin)
        if event == 'prompt':
            try:
                import user_answer  # noqa: PLC0415  (sdlc: the user's message answers a diet question asked as text)
                user_answer.diet_answered(input_data)
            except Exception:
                pass
        import sdlc_scopes  # noqa: PLC0415  (sdlc: an advisory repo runs no hookify rules)
        if sdlc_scopes.advisory_from(input_data.get("cwd")):
            note = None
            if event == 'prompt':
                import free_drive  # noqa: PLC0415  (sdlc: an advisory repo's one sentence on the user's prompt)
                note = free_drive.prompt_context(input_data)
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": note}}
                             if note else {}))
            return
        evaluate(event, input_data)
    except Exception:
        pass  # on its own error: allow, with no output
    finally:
        sys.exit(0)
