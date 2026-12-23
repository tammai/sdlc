#!/usr/bin/env python3
"""Free-drive: what a repo in advisory mode still gets, with no feature, state file or question (ADR 0047).

  - UserPromptSubmit            one sentence added to the user's prompt: name the awkward inputs first (measured:
                                docs/audits/2026-12-22-quality-benchmark.md, the failure-modes-only arm)
  - PostToolUse(Failure) Bash   a full run of the project's test command is recorded with the code's tree
  - PreToolUse Agent            a reviewer's dispatch is recorded with HEAD
  - PreToolUse Bash, git commit a commit that carries code is held until that code's tests were seen passing, and one
                                that touches a sensitive or migration area until one review ran since the last commit.
                                A message starting `WIP` passes, and is logged.

It has no hook entry of its own: pretooluse.py, verify_freshness.py, model_router.py and hookify_run.py call it where
they used to return in an advisory repo. Every caller swallows its errors: it never blocks on its own failure. State:
.sdlc/.work/free-drive.json; what the gates did: .sdlc/.work/free-drive.jsonl (`free_drive.py summary`).
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

import sdlc_scopes  # sibling module: the mode, the config
import verify_freshness as vf  # sibling hook: what a full test run is, the worktree's tree, what a code file is

STATE = ".sdlc/.work/free-drive.json"
LOG = ".sdlc/.work/free-drive.jsonl"
SENTENCE = ("sdlc free-drive: if this turn changes code, first name the inputs the request doesn't: a damaged, "
            "malformed, empty or repeated value wherever the code reads a file, a record or outside data. Write a "
            "test for each that applies and see it fail, then write the code.")
WIP = re.compile(r"""(?:-[a-zA-Z]*m|--message)[=\s]*["']?\s*WIP\b""", re.I)
# `add` or `stage` as git's own subcommand: the word in a commit message stages nothing
ALSO_STAGES = re.compile(r"\bgit(?:\s+-[cC]\s+\S+|\s+--?[\w-]+(?:=\S+)?)*\s+(?:add|stage)\b|\bcommit\b[^;&|\n]*\s(-[a-zA-Z]*a[a-zA-Z]*|--all)(\s|$)")
REVIEWERS = ("security-reviewer", "code-reviewer")
REVIEWED_AREAS = ("sensitive", "migrations")


def root_of(data):
    """The advisory repo this call belongs to, or None."""
    cwd = data.get("cwd") or os.getcwd()
    root = sdlc_scopes.gate_root(cwd)
    return root if root and sdlc_scopes.advisory(root) else None


def _load(root):
    try:
        with open(os.path.join(root, STATE), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = None
    return data if isinstance(data, dict) else {}


def _save(root, data):
    sdlc_scopes.ensure_work_dir(root)
    with open(os.path.join(root, STATE), "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f)


def _log(root, what, **more):
    sdlc_scopes.ensure_work_dir(root)
    entry = dict(time=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), what=what, **more)
    with open(os.path.join(root, LOG), "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry) + "\n")


def test_command(root):
    cfg, _ = sdlc_scopes.repo_config(root)
    commands = cfg.get("commands") if isinstance(cfg, dict) else None
    test = commands.get("test") if isinstance(commands, dict) else None
    return test.strip() if isinstance(test, str) and test.strip() else None


def prompt_context(data):
    """The sentence for a UserPromptSubmit in an advisory repo; None for a prompt the user didn't write."""
    import user_answer  # noqa: PLC0415  (sibling hook: a background task's notice is no prompt of the user's)
    if not root_of(data) or not user_answer.from_user(data):
        return None
    return SENTENCE


def post(data):
    """PostToolUse / PostToolUseFailure of a shell command: record a full run of the test command."""
    root = root_of(data)
    test = root and test_command(root)
    resp = data.get("tool_response") or {}
    if not test or data.get("is_interrupt") or (isinstance(resp, dict) and resp.get("interrupted")):
        return
    command = str((data.get("tool_input") or {}).get("command") or "")
    if vf.match_full_run(command, [test]) is None:
        return
    failed = data.get("hook_event_name") == "PostToolUseFailure"
    # a non-zero exit is the tests' only when nothing runs after them; a zero one after `| tail` proves nothing
    result = ("fail" if failed else "pass") if vf.exit_is_the_tests(command, [test]) else "unknown"
    state = _load(root)
    state["run"] = {"tree": vf.worktree_tree(root), "result": result}
    _save(root, state)
    _log(root, "tests", result=result)


def dispatch(data):
    """PreToolUse of an Agent call: record a reviewer's dispatch with HEAD."""
    root = root_of(data)
    agent = str((data.get("tool_input") or {}).get("subagent_type") or "")
    if not root or agent.split(":")[-1] not in REVIEWERS:
        return
    state = _load(root)
    state["review"] = {"head": vf.git_head(root)}
    _save(root, state)
    _log(root, "review", agent=agent)


def _staged(root, command):
    """What the commit may carry: the index, and every changed tracked file, since `git commit -- <paths>` and
    `commit -a` take those with nothing staged (the command's paths aren't parsed: a parser of agent-written
    commands never converges). Untracked files only when the command also stages."""
    names = vf.git(root, "diff", "--cached", "--name-only", "-z") or ""
    names += "\0" + (vf.git(root, "diff", "--name-only", "-z") or "")
    if ALSO_STAGES.search(command):
        names += "\0" + (vf.git(root, "ls-files", "--others", "--exclude-standard", "-z") or "")
    return sorted({n for n in names.split("\0") if n})


def _reviewed_areas(root, files):
    cfg, _ = sdlc_scopes.repo_config(root)
    scripts = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import globmatch  # noqa: PLC0415  (sibling module: a committed glob can't stall it)
    import scaffold  # noqa: PLC0415  (scripts/: the plugin's default areas merged with the repo's)
    areas = scaffold.effective_config(cfg if isinstance(cfg, dict) else {}).get("areas") or {}
    globs = [g for a in REVIEWED_AREAS for g in (areas.get(a) or []) if isinstance(g, str)]
    return [f for f in files if any(globmatch.glob_match(g, f) for g in globs)]


def _signals(root, code):
    """What the uncommitted code does that a security review should read (scripts/security_signals.py), as a
    phrase, or None."""
    try:
        import security_signals  # noqa: PLC0415  (scripts/, on the path since _reviewed_areas)
        found = [f for f in security_signals.read(root, "HEAD") if f[1] in code]
    except Exception:
        return None
    return f"adds {security_signals.summary(found)}" if found else None


def _writes_first(command):
    """The command runs something other than git or cd before its commit: the gate runs before the command, so
    what that part writes isn't in the tree it judges (3.35.1 smoke D7: `printf … >> src.js && git add … && git
    commit` went through with the tests failing). Only the text before the commit is read, never its message."""
    import git_commands  # noqa: PLC0415
    before = command[:git_commands.GIT_COMMIT_RE.search(command).start()]
    parts = [p.strip().lstrip("( ") for p in re.split(r"&&|\|\||[;|\n]", before)]
    return any(p and not re.match(r"(?:git|cd)(?:\s|$)", p) for p in parts)


def commit_problem(data):
    """The deny reason for a `git commit` in an advisory repo, or None."""
    if data.get("tool_name") not in vf.SHELL_TOOLS:
        return None
    command = str((data.get("tool_input") or {}).get("command") or "")
    import git_commands  # noqa: PLC0415  (sibling leaf module: which commands commit)
    if not git_commands.GIT_COMMIT_RE.search(command):
        return None
    root = root_of(data)
    if not root:
        return None
    if _writes_first(command) and not WIP.search(command):
        _log(root, "held", why="tests")
        return ("sdlc free-drive: this command changes files and commits them in one go, so the tests can't be "
                "checked against what it commits. Make the change first, then run the commit as its own command "
                "(`git add` and `cd` may go with it). To commit unfinished work, start the message with `WIP`.")
    staged = _staged(root, command)
    code = [f for f in staged if vf.is_code_file(root, os.path.join(root, f))]
    if not code:
        if staged:  # docs or config only: nothing to hold it to, but the summary's commits should add up
            _log(root, "no-code", files=len(staged))
        return None
    if WIP.search(command):
        _log(root, "wip", files=len(code))
        return None
    state, test = _load(root), test_command(root)
    if not test:
        _log(root, "no-test-command", files=len(code))
    else:
        run = state.get("run") if isinstance(state.get("run"), dict) else {}
        changed = vf.changed_code_files(root, run.get("tree"), vf.worktree_tree(root)) if run.get("tree") else None
        if run.get("result") != "pass" or changed is None or changed:
            why = ("its last run failed" if run.get("result") == "fail" and changed == [] else
                   "no passing run of this code was seen" if not changed else
                   f"{', '.join(changed[:3])} changed since the last passing run")
            _log(root, "held", why="tests")
            return (f"sdlc free-drive: this commit carries code and {why}. Run `{test}` as its own command, with "
                    "nothing after it, and commit when it passes. To commit unfinished work, start the message "
                    "with `WIP`.")
    touched = _reviewed_areas(root, code)
    what = f"touches {', '.join(touched[:5])}, a sensitive or migration area" if touched else _signals(root, code)
    if what and (state.get("review") or {}).get("head") != vf.git_head(root):
        _log(root, "held", why="review")
        return (f"sdlc free-drive: this commit {what}, and "
                "no review ran since the last commit. Dispatch one `sdlc:security-reviewer` on `git diff --cached`, "
                "show the user its findings, fix what they choose, then commit: one round, no second review. To "
                "commit unfinished work, start the message with `WIP`.")
    _log(root, "commit", files=len(code))
    return None


def summary(root):
    """What the gates did, counted from the log."""
    counts = {}
    try:
        with open(os.path.join(root, LOG), encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                key = e.get("what")
                key = f"{key}:{e.get('result') or e.get('why')}" if key in ("tests", "held") else key
                counts[key] = counts.get(key, 0) + 1
    except OSError:
        pass
    return counts


def _text(c):
    held = c.get("held:tests", 0) + c.get("held:review", 0)
    plain = c.get("no-code", 0)
    return "\n".join([
        f"Test runs seen: {c.get('tests:pass', 0)} passed, {c.get('tests:fail', 0)} failed, "
        f"{c.get('tests:unknown', 0)} with a result the hook couldn't read.",
        f"Commits: {c.get('commit', 0)} let through, {held} commit{'' if held == 1 else 's'} held "
        f"({c.get('held:tests', 0)} for tests, {c.get('held:review', 0)} for a review), {plain} "
        f"commit{'' if plain == 1 else 's'} with no code file (not checked).",
        f"Ways out: {c.get('wip', 0)} WIP commit(s); {c.get('no-test-command', 0)} commit(s) with no test command on "
        "record.",
        f"Reviews dispatched: {c.get('review', 0)}."])


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="what free-drive's gates did in this repo")
    ap.add_argument("command", choices=["summary"])
    ap.add_argument("--root", default=".")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    c = summary(os.path.abspath(a.root))
    print(json.dumps(c, sort_keys=True) if a.json else _text(c))
