#!/usr/bin/env python3
"""sdlc doctor table: a turn that ran `doctor.py --format md` ends with that table in the reply.

The user doesn't see a command's output (the transcript folds it), so /sdlc:doctor tells the agent to start its reply
with the table copied unchanged. On Sonnet the reply summarised it instead ("results as in the table above"), in the
3.26.1 smoke test and again in 3.31.7's after the command's text was sharpened: the instruction alone didn't hold.

Stop: when this turn (since the user's last prompt) ran doctor.py with `--format md` and the reply after its result
doesn't hold every row of the table it printed, the turn is sent back once with the reason. `stop_hook_active` (the
turn already sent back) ends it whatever the reply. Any error, a missing transcript or no doctor run: no output.
"""
import json
import os
import sys
import time

WAIT = 3.0  # seconds to wait for a reply the transcript doesn't hold yet
TAIL = 4 * 1024 * 1024  # the transcript's last bytes read: a turn's doctor call and reply are near the end


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(c.get("text") or "" for c in content or [] if isinstance(c, dict) and c.get("type") == "text")


def is_prompt(entry):
    """A prompt the user typed: a user entry whose content is text, not a tool result."""
    if entry.get("type") != "user" or entry.get("isMeta"):
        return False
    content = (entry.get("message") or {}).get("content")
    return isinstance(content, str) or any(isinstance(c, dict) and c.get("type") == "text" for c in content or [])


def turn(path):
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        f.seek(max(0, f.tell() - TAIL))
        lines = f.read().decode("utf-8", errors="replace").splitlines()
    entries = []
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            entries.append(entry)
    start = max((i for i, e in enumerate(entries) if is_prompt(e)), default=-1)
    return entries[start + 1:]


def owed(entries, last=""):
    """The table rows the last doctor --format md call printed that the reply after it doesn't hold, or []; None
    while no reply follows the table."""
    calls, table, reply = set(), None, []
    for e in entries:
        content = (e.get("message") or {}).get("content")
        for c in content if isinstance(content, list) else []:
            if not isinstance(c, dict):
                continue
            if c.get("type") == "tool_use" and c.get("name") in ("Bash", "PowerShell"):
                command = str((c.get("input") or {}).get("command") or "")
                if "doctor.py" in command and "--format md" in command:
                    calls.add(c.get("id"))
            elif c.get("type") == "tool_result" and c.get("tool_use_id") in calls:
                table, reply = text_of(c.get("content")), []
            elif c.get("type") == "text" and e.get("type") == "assistant" and table is not None:
                reply.append(c.get("text") or "")
    if not table:
        return []
    reply.append(last)  # Stop's own `last_assistant_message`: the reply, whether or not the transcript has it yet
    if not "".join(reply).strip():
        return None  # no reply after the table yet
    said = " ".join(" ".join(reply).split())
    rows = [" ".join(line.split()) for line in table.splitlines() if line.startswith("| ") and "---" not in line]
    return [r for r in rows if r not in said]


def main():
    data = json.load(sys.stdin)
    if data.get("hook_event_name") != "Stop" or data.get("stop_hook_active"):
        return
    path = data.get("transcript_path")
    if not path or not os.path.isfile(path):
        return
    last = data.get("last_assistant_message")
    last = last if isinstance(last, str) else ""
    missing = owed(turn(path), last)
    # Claude Code can run Stop before the reply's entry is in the transcript (3.35.1 smoke B2: a reply that held
    # the whole table was sent back, and in the rerun the entry still wasn't there after 3 s). The input's
    # `last_assistant_message` is the reply; the wait is only for a Claude Code that doesn't send it
    waited = 0.0
    while missing is None and waited < WAIT:
        time.sleep(0.25)
        waited += 0.25
        missing = owed(turn(path), last)
    if missing is None:
        missing = ["the table (the reply has no text)"]
    if missing:
        print(json.dumps({"decision": "block", "reason": (
            "sdlc: /sdlc:doctor's reply starts with the table doctor.py printed, copied unchanged (every row, the ✅ "
            "ones too, and the totals line): the user doesn't see a command's output. Reply again with the whole "
            f"table first, then your notes. Missing, for one: {missing[0]}")}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        main()
    except Exception:
        pass
    sys.exit(0)
