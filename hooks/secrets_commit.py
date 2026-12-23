"""A commit that would add a local secrets file (`.env*`, `.dev.vars*`) is refused (ADR 0046).

Judged from the repo, not from the command's words: at a `git commit`, the files staged as new, plus, when the same
command also stages (`git add`, `commit -a`), the untracked files git doesn't ignore. A file git already tracks
passes: the repo decided to keep it. Best effort, like every guard that reads a command (knowledge/gotchas/
hooks-read-command-text.md): a commit made inside a script isn't seen.
"""
import os
import re
import subprocess

import git_commands  # sibling leaf module: which commands commit
import secrets_guard  # sibling hook: which file names are secrets files

TIMEOUT = 3
# `add` or `stage` as git's own subcommand: the word in a commit message stages nothing
STAGES = re.compile(r"\bgit(?:\s+-[cC]\s+\S+|\s+--?[\w-]+(?:=\S+)?)*\s+(?:add|stage)\b|\bcommit\b[^;&|\n]*\s(-[a-zA-Z]*a[a-zA-Z]*|--all)(\s|$)")


def _git(root, *args):
    try:
        p = subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", root] + list(args), capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=TIMEOUT)
    except (OSError, subprocess.SubprocessError, ValueError):
        return []
    return [e for e in p.stdout.decode("utf-8", errors="replace").split("\0") if e] if p.returncode == 0 else []


def problem(data):
    """The deny reason for a PreToolUse call, or None."""
    if data.get("tool_name") not in ("Bash", "PowerShell"):
        return None
    command = str((data.get("tool_input") or {}).get("command") or "")
    if not re.search(r"\bgit\b", command) or not git_commands.GIT_COMMIT_RE.search(command):
        return None
    cwd = os.path.abspath(data.get("cwd") or os.getcwd())
    new = _git(cwd, "diff", "--cached", "--name-only", "--diff-filter=A", "-z")
    if STAGES.search(command):
        new += _git(cwd, "ls-files", "--others", "--exclude-standard", "-z")
    found = sorted({f for f in new if secrets_guard.is_secret(os.path.basename(f))})
    if not found:
        return None
    return (f"sdlc secrets guard: this commit would add {', '.join(found[:5])} to git, where a secret stays in the "
            "history for good. Add it to .gitignore and unstage it (`git rm --cached <file>`), or commit a "
            "`.example` copy without the values. If it holds no secret and belongs in the repo, the user commits it "
            "themselves.")
