"""The folder a shell call started in. Claude Code gives PostToolUse the folder after the command (checked live on
2.1.356): a `cd` that carries over is already in it, so a hook that reads where the tests ran from the command's own
`cd` applied it twice. PreToolUse sees the folder before; it is kept here by the call's id for the Post hook.

Never raises: on any error the Post hook reads the payload's cwd, as before."""
import json
import os
import re

import sdlc_scopes

FILE = os.path.join(".sdlc", ".work", "call-cwd.json")
KEEP = 16
CD = re.compile(r"\bcd\s")


def _root(cwd):
    root = sdlc_scopes.session_project(cwd) or cwd
    return root if root and os.path.isdir(os.path.join(root, ".sdlc")) else None


def _load(root):
    try:
        with open(os.path.join(root, FILE), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = None
    return data if isinstance(data, dict) else {}


def record(data):
    """PreToolUse: keep this call's folder when its command changes folder."""
    try:
        call, cwd = data.get("tool_use_id"), data.get("cwd")
        command = (data.get("tool_input") or {}).get("command")
        if not (isinstance(call, str) and call and isinstance(cwd, str) and isinstance(command, str)
                and CD.search(command)):
            return
        root = _root(cwd)
        if not root:
            return
        calls = _load(root)
        calls[call] = cwd
        calls = dict(list(calls.items())[-KEEP:])
        sdlc_scopes.ensure_work_dir(root)
        tmp = os.path.join(root, FILE + f".{os.getpid()}.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(calls, f)
        os.replace(tmp, os.path.join(root, FILE))
    except Exception:
        pass


def before(data):
    """Post: the folder the call started in, else the payload's own."""
    cwd = data.get("cwd")
    try:
        call = data.get("tool_use_id")
        root = _root(cwd) if isinstance(call, str) and call else None
        kept = _load(root).get(call) if root else None
        return kept if isinstance(kept, str) and kept else cwd
    except Exception:
        return cwd
