#!/usr/bin/env python3
"""sdlc control app (spec 14, CLP-FR-014): asks the registered control app whether the owner approved a plan or a
queue row, for state.py's move out of Define and intake.py's approved rows.

Config `"control_app": {"endpoint_file": "<path>"}` (`~` allowed), accepted through the trust anchor
(sdlc_scopes.control_app). The endpoint file holds one line, the path of the app's unix socket. One request line goes
there, one reply line comes back (the app's v1 line protocol, `kind` routing):

  {"v": 1, "kind": "approval", "session_key": "<AF_SESSION_KEY or ''>",
   "payload": {"subject": "plan" | "queue", "repo": "<real path>", "key": "<feature> | Q-<n>", "digest": "<hex>",
               "plan": "<plan file, relative to repo>"}}           (plan: subject plan only)
  {"v": 1, "ok": true, "stdout": "{\"approved\": true, \"subject\": …, \"repo\": …, \"key\": …, \"digest\": …}"}

The app answers approved only for an approval the owner clicked, recorded for that subject, repo, key and digest.
`digest`: for a plan, the SHA-256 (hex) of the plan file's bytes; for a queue row, intake.py's digest of its Request
and Source (`intake.py list` prints it). Anything else, no endpoint, no socket, no answer within BUDGET seconds, a
malformed or mismatched reply, counts as not approved (fail closed), with the reason. Stdlib only, Python 3.9+.
"""
import hashlib
import json
import os
import socket
import time

KIND = "approval"
BUDGET = 2.0  # seconds for the whole exchange: intake.py's callers run inside hooks' 10 s too
MAX_REPLY = 64 * 1024


def plan_digest(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _endpoint(value):
    path = os.path.expanduser(value)
    if not os.path.isabs(path):
        raise ValueError(f"control_app endpoint_file isn't an absolute path: {value}")
    with open(path, "rb") as f:
        line = f.read(4096).decode("utf-8").strip().splitlines()
    if not line or not os.path.isabs(line[0]):
        raise ValueError(f"{path} holds no socket path")
    return line[0]


def ask(app, subject, repo, key, digest, plan=None):
    """(approved, reason): whether the control app `app` (sdlc_scopes.control_app's value) says the owner approved
    `key` at `repo` with this digest. Never raises."""
    import sdlc_scopes  # noqa: PLC0415  (sibling module)
    if app == sdlc_scopes.APP_INVALID:
        return False, "config control_app is malformed: it needs {\"endpoint_file\": \"<path>\"}"
    if not hasattr(socket, "AF_UNIX"):
        return False, "this Python has no unix sockets, so the control app can't be asked"
    payload = {"subject": subject, "repo": os.path.realpath(repo), "key": key, "digest": digest}
    if plan:
        payload["plan"] = plan
    request = {"v": 1, "kind": KIND, "session_key": os.environ.get("AF_SESSION_KEY", ""), "payload": payload}
    deadline = time.monotonic() + BUDGET
    try:
        path = _endpoint(app)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(BUDGET)
            s.connect(path)
            s.sendall((json.dumps(request) + "\n").encode("utf-8"))
            data = b""
            while b"\n" not in data and len(data) < MAX_REPLY:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise TimeoutError("no answer in time")
                s.settimeout(left)
                chunk = s.recv(4096)
                if not chunk:
                    break
                data += chunk
    except Exception as e:  # noqa: BLE001  (no app, no socket, too slow: not approved)
        return False, f"the control app didn't answer ({type(e).__name__}: {e}); is it running?"
    try:
        reply = json.loads(data.split(b"\n", 1)[0].decode("utf-8"))
        answer = json.loads(reply["stdout"]) if reply.get("ok") is True else None
    except Exception:  # noqa: BLE001
        answer = None
    if not isinstance(answer, dict):
        return False, "the control app's reply wasn't an approval answer (does it know `kind: approval`?)"
    if any(answer.get(k) != payload[k] for k in ("subject", "repo", "key", "digest")):
        return False, "the control app answered about something else"
    if answer.get("approved") is not True:
        return False, "the owner hasn't approved it in the control app (or approved another version of it)"
    return True, "approved in the control app"
