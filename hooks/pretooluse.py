#!/usr/bin/env python3
"""PreToolUse hook executor for hookify plugin.

This script is called by Claude Code before any tool executes.
It reads .claude/hookify.*.local.md files and evaluates rules.
"""

import os
import sys
import json

try:
    import hookify_run  # the rule run, shared with stop.py and userpromptsubmit.py
except Exception:
    sys.exit(0)  # never blocks or speaks on its own error (.claude/rules/hooks.md)


def _target_repo(input_data):
    """The sdlc repo below a session started above it that this call acts in, or None (sdlc_layout.target_repo)."""
    try:
        import sdlc_layout
        import sdlc_scopes
        return sdlc_layout.target_repo(sdlc_scopes.session_project(input_data.get('cwd')), input_data.get('tool_name', ''),
                                       input_data.get('tool_input'), input_data.get('cwd'))
    except Exception:
        return None


def _recorded_test_write(input_data):
    """sdlc patch (spec 03 S3): the deny reason when this call writes a recorded acceptance test or its manifest, in
    a repo with acceptance/manifest.json (hooks/role_guard.py bundle_problem); else None, and None on its own error.
    It runs here because this hook already runs on exactly these tools, for every host (hosts/hook.py)."""
    try:
        import role_guard
        import sdlc_scopes
        project = os.path.abspath(sdlc_scopes.session_project(input_data.get('cwd')) or input_data.get('cwd')
                                  or os.getcwd())
        target = _target_repo(input_data)
        # The repo the call is routed to, and the session's own root: at a workbench's root that covers every app
        # repo's recorded tests, whatever path or folder change the command uses to reach them
        return ((target and role_guard.bundle_problem(input_data, target))
                or role_guard.bundle_problem(input_data, project))
    except Exception:
        return None


def _guarded_root(input_data):
    """The root the workbench guards judge a call from: the session's project, else the workbench above the call's
    folder, else that folder."""
    import sdlc_scopes
    cwd = input_data.get('cwd') or os.getcwd()
    return os.path.abspath(sdlc_scopes.session_project(cwd) or sdlc_scopes.workbench_root(cwd, guarded=True) or cwd)


def _unbranched_write(input_data):
    """The unbranched-repo check alone (a process gate, off in advisory); None on its own error."""
    try:
        import role_guard
        return role_guard.unbranched_problem(input_data, _guarded_root(input_data))
    except Exception:
        return None


def role_guard_read_only(input_data):
    """The read-only guard alone, before anything reads the mode (a config that hangs can't delay it)."""
    try:
        import role_guard
        return role_guard.read_only_problem(input_data, _guarded_root(input_data))
    except Exception:
        return None


MEMORY_DENY = ("sdlc: this project keeps lessons in the repo, not in your memory, which stays on one machine and "
               "account. File it with sdlc:managing-knowledge (CLAUDE.md, a .claude/rules/ file or a knowledge/ "
               "doc) and commit it with the work. Only a note about this user's own setup (their editor, their "
               "shell) belongs in memory, as a `user` memory.")


def _memory_type(text):
    """The `type:` a memory file's frontmatter names (top level or under metadata), or None."""
    if not text.startswith("---"):
        return None
    for line in text.split("\n")[1:]:
        if line.strip() == "---":
            break
        key, _, value = line.strip().partition(":")
        if key == "type" and value.strip():
            return value.strip().strip("'\"").lower()
    return None


def _memory_write(input_data):
    """The deny reason when a set-up project's session writes a lesson into Claude Code's auto-memory
    (<config>/projects/<slug>/memory/*.md): its own system prompt tells the agent to, and that outweighs the
    project's written rule, so the rule needs a gate. `user` memories (personal setup) and the MEMORY.md index pass.
    None outside a project with .sdlc/ and on its own error."""
    try:
        if input_data.get("tool_name") not in ("Write", "Edit", "MultiEdit"):
            return None
        tool_input = input_data.get("tool_input") or {}
        path = os.path.abspath(str(tool_input.get("file_path") or ""))
        parts = path.replace("\\", "/").split("/")
        if (len(parts) < 4 or parts[-2] != "memory" or parts[-4] != "projects" or not path.endswith(".md")
                or parts[-1] == "MEMORY.md"):
            return None
        import sdlc_scopes
        d = os.path.abspath(sdlc_scopes.session_project(input_data.get('cwd')) or input_data.get('cwd')
                            or os.getcwd())
        while not os.path.isdir(os.path.join(d, ".sdlc")):
            if os.path.dirname(d) == d:
                return None
            d = os.path.dirname(d)
        if input_data["tool_name"] == "Write":
            kind = _memory_type(str(tool_input.get("content") or ""))
        else:
            edits = tool_input.get("edits") if input_data["tool_name"] == "MultiEdit" else [tool_input]
            new = [_memory_type("---\n" + str((e or {}).get("new_string") or "")) for e in edits or []]
            try:
                with open(path, encoding="utf-8") as f:
                    kind = _memory_type(f.read())
            except OSError:
                kind = None
            kind = next((k for k in new if k), None) or kind
        return None if kind == "user" else MEMORY_DENY
    except Exception:
        return None


def _monitor_commit(input_data):
    """The deny reason when a Monitor command commits or pushes: the commit and push security reviews run after a
    Bash or PowerShell call, and a Monitor call's end isn't its command's, so it would skip them. The review hook's
    own patterns decide, so Monitor is denied exactly where Bash would get a commit or push review."""
    if input_data.get("tool_name") != "Monitor":
        return None
    command = str((input_data.get("tool_input") or {}).get("command") or "")
    try:
        import git_commands  # a leaf module: the review hook's own patterns, nothing else
        reviewed = git_commands.GIT_COMMIT_RE.search(command) or git_commands.GIT_PUSH_RE.search(command)
    except Exception:  # never off on an error: anything that looks like a commit or push is denied
        import re
        reviewed = re.search(r"\bg(?:i)?t\b.*\b(?:commit|push|submit|create|modify)\b", command)
    if reviewed:
        return ("sdlc: run git commit and git push with the Bash tool, not Monitor: they get their security review "
                "there.")
    return None


def main():
    """Main entry point for PreToolUse hook."""
    try:
        # Read input from stdin
        input_data = json.load(sys.stdin)
        import sdlc_scopes  # noqa: PLC0415
        # first: the read-only guard holds in every mode, and so does the knowledge rule (advisory projects get it)
        reason = role_guard_read_only(input_data) or _memory_write(input_data)
        # advisory: only a workbench's read-only guard still decides (it protects other teams' repos)
        advisory = not reason and sdlc_scopes.advisory_from(input_data.get("cwd"))
        reason = reason or (None if advisory else _unbranched_write(input_data)) or (
            None if advisory else _recorded_test_write(input_data) or _monitor_commit(input_data))
        if reason:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                     "permissionDecisionReason": reason}}))
            return
        if advisory:  # no hookify rules either
            print(json.dumps({}))
            return

        # Determine event type for filtering
        # For PreToolUse, we use tool_name to determine "bash" vs "file" event
        tool_name = input_data.get('tool_name', '')

        # Any other tool gets only `event: all` rules: load_rules(None) would add stop and prompt rules too
        event = 'all'
        if tool_name in ('Bash', 'PowerShell'):
            event = 'bash'
        elif tool_name in ['Edit', 'Write', 'MultiEdit', 'NotebookEdit']:
            event = 'file'

        hookify_run.evaluate(event, input_data, extra_root=_target_repo(input_data))

    except Exception:
        pass  # on its own error: allow, with no output

    finally:
        # ALWAYS exit 0 - never block operations due to hook errors
        sys.exit(0)


if __name__ == '__main__':
    main()
