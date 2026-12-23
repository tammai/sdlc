"""Work this session did not write isn't thrown away without a question (ADR 0049).

Three commands can lose work for good: a recursive `rm` of a folder, a `git reset --hard` (or `checkout -- .`,
`restore .`), and a `git clean -f`. Each is judged by what it would remove, not by its words: files git can't give
back (changed or never committed, not ignored) that were last written before this session started. What the session
wrote itself, a build output and a committed file pass, so the agent's own clean-up isn't questioned. A fourth, a
force push that names no branch while on main or master, is refused like one that names it.

The session's start is the first timestamp in its transcript; without one nothing is asked. Best effort, like every
guard that reads a command (knowledge/gotchas/hooks-read-command-text.md): a target behind a variable, a glob or a
script isn't seen.
"""
import json
import os
import re
import shlex
import subprocess
import tempfile
import time
from datetime import datetime, timezone

BUDGET = 4  # seconds for every git call and walk together, well inside the hook's 10
WALK = 3000  # entries looked at below a folder git doesn't hold
_GIT = r"\bgit(?:\s+-[cC]\s+\S+|\s+--?[\w-]+(?:=\S+)?)*\s+"
RESET = re.compile(_GIT + r"(?:reset\b[^;&|\n]*\s--hard\b|checkout\s+(?:-\S+\s+)*--\s+\.(?:\s|$)"
                   r"|restore\s+(?:-\S+\s+)*\.(?:\s|$))")
CLEAN = re.compile(_GIT + r"clean\b(?![^;&|\n]*\s(?:-[a-zA-Z]*n|--dry-run)\b)[^;&|\n]*\s-[a-zA-Z]*f")
PUSH = re.compile(_GIT + r"push\b([^;&|\n]*)")
FORCE = re.compile(r"(?:^|\s)(?:--force(?:-with-lease|-if-includes)?(?:=\S+)?|-[a-zA-Z]*f[a-zA-Z]*)(?=\s|$)")
RM = re.compile(r"(?:^|[;&|(\n])\s*(?:sudo\s+)?rm\s+([^;&|\n)]*)")
REBUILT = {"node_modules", "dist", "build", "target", "__pycache__", ".venv", "venv", ".next", ".nuxt", ".cache",
           "coverage", ".pytest_cache", ".turbo", "out"}


class _Late(Exception):
    """git didn't answer inside the budget: the guard asks, since a killed hook lets the call through."""


class _Clock:
    def __init__(self):
        self.end = time.monotonic() + BUDGET

    def left(self):
        return max(0.1, self.end - time.monotonic())


def _git(clock, root, *args):
    try:
        p = subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", root] + list(args), capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=clock.left())
    except subprocess.TimeoutExpired:
        raise _Late() from None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return p.stdout.decode("utf-8", errors="replace") if p.returncode == 0 else None


def session_start(data):
    """When the session began, in epoch seconds: the first timestamp in its transcript, else None."""
    try:
        with open(data.get("transcript_path") or "", encoding="utf-8", errors="replace") as f:
            for _ in range(60):
                line = f.readline()
                if not line:
                    break
                try:
                    stamp = json.loads(line).get("timestamp")
                except (ValueError, AttributeError):
                    continue
                if isinstance(stamp, str):
                    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(timezone.utc).timestamp()
    except (OSError, ValueError):
        pass
    return None


def _older(path, start):
    try:
        return os.path.isfile(path) and os.path.getmtime(path) < start
    except OSError:
        return False


def _uncommitted(clock, folder, start, untracked):
    """Files below `folder` git can't give back and this session didn't write: `untracked` picks the never-committed
    ones (True), the changed tracked ones (False) or both (None)."""
    top = (_git(clock, folder, "rev-parse", "--show-toplevel") or "").strip()
    out = _git(clock, folder, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--", ".") if top else None
    found = []
    for entry in (out or "").split("\0"):
        if len(entry) < 4 or (untracked is not None and (entry[:2] == "??") != untracked):
            continue
        if _older(os.path.join(top, entry[3:]), start):
            found.append(entry[3:])
    return found


def _in_temp(path):
    roots = {os.path.realpath(tempfile.gettempdir()), "/tmp", "/private/tmp", "/var/folders", "/private/var/folders"}
    real = os.path.realpath(path)
    return any(real == r or real.startswith(r.rstrip("/\\") + os.sep) for r in roots)


def _walk_old(folder, start):
    seen = 0
    for base, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in REBUILT and d != ".git"]
        for name in files:
            seen += 1
            if seen > WALK:
                return []
            if _older(os.path.join(base, name), start):
                return [os.path.join(base, name)]
    return []


def _rm_targets(command, cwd):
    for args in RM.findall(command):
        try:
            words = shlex.split(args)
        except ValueError:
            continue
        if not any(re.fullmatch(r"-[a-zA-Z]*[rR][a-zA-Z]*|--recursive", w) for w in words):
            continue
        for w in words:
            if w.startswith("-") or re.search(r"[$*?`\[{]", w):
                continue
            path = os.path.normpath(os.path.join(cwd, os.path.expanduser(w)))
            if os.path.isdir(path) and not os.path.islink(path):
                yield w, path


def _removed(clock, command, cwd, start):
    for word, path in _rm_targets(command, cwd):
        if os.path.basename(path) in REBUILT:
            continue
        inner = os.path.join(path, ".git", "config")
        if os.path.exists(inner):  # a whole repo: its history goes too
            if _older(inner, start) and not _in_temp(path):  # a copy under the temp folder keeps old times
                return word, ["its own git history"]
            continue
        if _git(clock, path, "rev-parse", "--show-toplevel"):
            found = _uncommitted(clock, path, start, None)
        else:
            found = [] if _in_temp(path) else _walk_old(path, start)
        if found:
            return word, found
    return None


def _names(found):
    return ", ".join(found[:3]) + (f" and {len(found) - 3} more" if len(found) > 3 else "")


def problem(data):
    """("ask" or "deny", the reason) for a PreToolUse shell call, or None."""
    if data.get("tool_name") not in ("Bash", "PowerShell"):
        return None
    command = str((data.get("tool_input") or {}).get("command") or "")
    if not re.search(r"\b(?:rm|git)\b", command):
        return None
    try:
        return _problem(data, command)
    except _Late:
        return "ask", ("sdlc: git took too long to say whether this command would delete uncommitted work from "
                       "before this session. Confirm only if nothing of yours can be lost.")


def _problem(data, command):
    cwd = os.path.abspath(data.get("cwd") or os.getcwd())
    clock = _Clock()
    for args in PUSH.findall(command):
        named = [w for w in args.split() if not w.startswith("-")]
        if FORCE.search(args) and (len(named) < 2 or named[1:] == ["HEAD"]):
            branch = (_git(clock, cwd, "symbolic-ref", "--short", "HEAD") or "").strip()
            if branch in ("main", "master"):
                return "deny", (f"sdlc: this force push names no branch and the current one is {branch}: it would "
                                "rewrite shared history. Rewriting main needs the user to do it themselves.")
    start = session_start(data)
    if start is None:
        return None
    hit = _removed(clock, command, cwd, start) if re.search(r"\brm\b", command) else None
    if hit:
        return "ask", (f"sdlc: `rm` of {hit[0]} would delete work from before this session that git can't give back: "
                       f"{_names(hit[1])}. Confirm only if it should go; otherwise commit or move it first.")
    for pattern, untracked, verb in ((RESET, False, "discard edits"), (CLEAN, True, "delete files")):
        found = _uncommitted(clock, cwd, start, untracked) if pattern.search(command) else []
        if found:
            return "ask", (f"sdlc: this would {verb} from before this session that were never committed: "
                           f"{_names(found)}. Confirm only if they should go; otherwise commit or `git stash` first.")
    return None
