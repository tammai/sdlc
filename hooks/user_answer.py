#!/usr/bin/env python3
"""sdlc user answer: lets an AskUserQuestion answer stand in for a typed prompt at the gates that need a person.

The trust anchor and the review round cap open only when the user replies. A prompt is one signal the agent can't fake;
an AskUserQuestion answer can be the other, but only if the agent didn't write it: the tool's input has an `answers`
field the caller may fill. So:
  - PreToolUse (this script, on AskUserQuestion): a call that arrives with `answers` already filled is denied; any
    other call's tool_use_id is recorded in .sdlc/.work/asked.json.
  - PostToolUse (trust_anchor.py, review_rounds.py, on AskUserQuestion): `answered()` counts the call as the user's
    reply only when its id was recorded here, and only for the question whose header names that gate. Its answers
    then come from the dialog, since only the harness runs a tool and reports PostToolUse.
Silent outside an active feature (at the project root, or at the gate root its config is read from: the
workbench of an app repo the session started in), unless the trust anchor shows a config change waiting for a reply
or the call asks an `Approve item` question (spec 14: a queue row's approval, often asked with no feature active); any
error: no output, which leaves the call allowed but
unrecorded, so its answer lifts nothing.
"""
import json
import os
import sys

import sdlc_layout  # sibling module: where feature state lives
import verify_freshness as vf  # sibling hook: project root

STATE = os.path.join(".sdlc", ".work", "asked.json")
KEEP = 50  # recorded ids; a PostToolUse follows its PreToolUse within the same turn
TOOL = "AskUserQuestion"
QUEUE_HEADER = "Approve item"  # plan_approval.py's queue question (spec 14, CLP-FR-005)
SECRETS_HEADER = "Secrets"  # setup's secrets question: a dialog of its own (scaffold.py SECRETS_HEADER; 3.30.3 C10)
DIET = os.path.join(".sdlc", ".work", "diet-question.json")  # context_diet.py --render's question (QUESTION there)
DIET_AGE = 3600  # seconds a rendered question holds the dialog; an older one is a setup abandoned, not this one


def diet_retold(root, questions):
    """A plugin question asked while context_diet.py's rendered question waits, without its table whole: the reason to
    deny it (3.30.0, 3.30.1 and 3.31.7 smoke: the table came back as one line of prose). The table asked: the record
    goes, so later plugin questions aren't held. None when there's nothing to hold."""
    import time  # noqa: PLC0415
    path = os.path.join(root, DIET)
    try:
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)
        rows = [" ".join(l.split()) for l in str(rec["question"]).splitlines() if l.startswith("|")]
        fresh = time.time() - float(rec["at"]) < DIET_AGE
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not rows or not fresh:
        return None
    texts = [" ".join(f"{q.get('header') or ''}\n{q.get('question') or ''}".split()) for q in questions]
    # a question about trimming, not any that names a plugin: /sdlc:eject's own question was refused for an hour
    # after a diet question asked in chat left the record behind (3.35.0 smoke H5)
    if not any(w in t.lower() for t in texts for w in ("diet", "trim", "turn off", "switch off", "disable")):
        return None
    if any(all(r in t for r in rows) for t in texts):
        os.remove(path)
        return None
    return (f"sdlc: the context-diet question's text is the `question` context_diet.py --render printed, pasted whole "
            f"(saved in {DIET.replace(os.sep, '/')}): the table, the saving and the proposed change, never retold in "
            "your words or a summary. Ask again with that text as the question.")


def diet_answered(data):
    """A message the user wrote ends the diet question's hold: asked as plain text (the step's fallback when the
    dialog refuses the table), the question never passes diet_retold, and its record held later dialogs for an hour
    (3.35.0 smoke H5). The dialog's own answer is no prompt, so a question still waiting is not let go by this."""
    root = vf.project_root(data.get("cwd"))
    if root and from_user(data):
        try:
            os.remove(os.path.join(root, DIET))
        except OSError:
            pass


def asks_queue_item(tool_input):
    """The call holds a question headed `Approve item`: recorded whether or not a feature is active."""
    return any(isinstance(q, dict) and (q.get("header") or "").strip().lower() == QUEUE_HEADER.lower()
               for q in (tool_input or {}).get("questions") or [])


def from_user(data):
    """False for a prompt the harness wrote: Claude Code fires UserPromptSubmit when a background task ends, with a
    prompt starting `<task-notification>`. A gate that takes the user's next message as their reply must not take
    that one, or the agent's own background command lifts it."""
    prompt = data.get("prompt")
    return not (isinstance(prompt, str) and prompt.lstrip().startswith("<task-notification>"))


def load(root):
    try:
        with open(os.path.join(root, STATE), encoding="utf-8") as f:
            ids = json.load(f)
        return [i for i in ids if isinstance(i, str)] if isinstance(ids, list) else []
    except (OSError, ValueError):
        return []


def answered(root, data, header):
    """The answer the user gave in the dialog to the question headed `header`, or None."""
    if data.get("hook_event_name") != "PostToolUse" or data.get("tool_name") != TOOL:
        return None
    if not data.get("tool_use_id") or data["tool_use_id"] not in load(root):
        return None
    tool_input = data.get("tool_input") or {}
    response = data.get("tool_response") if isinstance(data.get("tool_response"), dict) else {}
    answers = response.get("answers") or tool_input.get("answers") or {}
    for q in tool_input.get("questions") or []:
        if isinstance(q, dict) and (q.get("header") or "").strip().lower() == header.lower():
            answer = answers.get(q.get("question")) if isinstance(answers, dict) else None
            if isinstance(answer, str) and answer.strip():
                return answer.strip()
    return None


def config_notice_open(gate):
    """The trust anchor shows a config change waiting for the user's reply (`/sdlc:setup review-budget 300` with no
    feature active): its dialog's answer must count then too, or the reply lands one message late."""
    import sdlc_scopes  # noqa: PLC0415
    try:
        entry = sdlc_scopes._anchor_entry(gate)
        return bool(entry and entry.get("shown"))
    except Exception:
        return False


def main():
    data = json.load(sys.stdin)
    if data.get("hook_event_name") != "PreToolUse" or data.get("tool_name") != TOOL:
        return
    root = vf.project_root(data.get("cwd"))
    import sdlc_scopes  # noqa: PLC0415
    if not root or sdlc_scopes.advisory_from(root):
        return
    questions = [q for q in (data.get("tool_input") or {}).get("questions") or [] if isinstance(q, dict)]
    if len(questions) > 1 and any((q.get("header") or "").strip().lower() == SECRETS_HEADER.lower()
                                  for q in questions):
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": "sdlc: ask the secrets store in a dialog of its own, its question alone with "
                                        "the four options `scaffold.py secrets --propose` printed, after the deploy "
                                        "step; ask the other questions in their own call."}}))
        return
    retold = diet_retold(root, questions)
    if retold:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": retold}}))
        return
    approvals = {"approve plan", QUEUE_HEADER.lower()}
    if any((q.get("header") or "").strip().lower() in approvals for q in questions) and sdlc_scopes.control_app(root):
        print(json.dumps({"hookSpecificOutput": {  # CLP-FR-014: the app records approvals; an answer here counts for nothing
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": "sdlc: this repo's approvals are the control app's (config control_app): the "
                                        "owner approves the plan or queue item there, and an answer here counts for "
                                        "nothing. Don't ask; end the turn. The app sends a message once the owner "
                                        "has approved or asked for changes; then run the advance (or intake) again."}}))
        return
    gate = sdlc_scopes.gate_root(root) or root  # a workbench's app repo: its features wait at the workbench
    if not list(sdlc_layout.active(root)) and not (os.path.realpath(gate) != os.path.realpath(root)
                                                   and list(sdlc_layout.active(gate))) and not config_notice_open(gate) \
            and not asks_queue_item(data.get("tool_input")):
        return  # setup asks too, before it ignores .sdlc/.work/
    if (data.get("tool_input") or {}).get("answers"):
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": "sdlc: ask without `answers`; the user picks the answer in the dialog."}}))
        return
    if not data.get("tool_use_id"):
        return
    ids = (load(root) + [data["tool_use_id"]])[-KEEP:]
    sdlc_scopes.write_record(root, STATE, ids)  # a fresh .sdlc/.work ignores itself (an app repo's included)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        main()
    except Exception:
        pass
    sys.exit(0)
