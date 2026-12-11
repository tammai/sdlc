#!/usr/bin/env python3
"""sdlc plan approval (ADR 0031): records the user's approval of a plan waiting at Define, which `state.py advance <f> 2`
needs under config `approval` (`ml`: every M and L; `always`: S too).

Two signals count, both the user's own:
  - PostToolUse on AskUserQuestion: the answer `Approve` to a question headed `Approve plan` whose call
    user_answer.py recorded (so the agent didn't pre-fill it). It approves the one waiting feature the question names;
    any other answer takes back that feature's earlier approval.
  - UserPromptSubmit: a prompt that is exactly `approve` (the only feature waiting) or `approve <feature>`, for hosts
    without the dialog. Any other prompt approves nothing (a resumed session's first prompt or autopilot's is a prompt
    too) and takes back the waiting features' approvals: it may ask for a change to the plan.
The record is .sdlc/.work/approvals.json, agent-writable like the other .sdlc/.work records (a notice-level
protection, docs/wiki/Limitations.md). The track a plan is approved at lives in the state file (`Approval floor:`,
state.py). Prints nothing; any error leaves nothing recorded.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

import sdlc_layout  # sibling module: where feature state lives
import sdlc_scopes  # sibling module: the policy, guarded reads and writes
import user_answer  # sibling hook: a question-tool answer the agent didn't write
import verify_freshness as vf  # sibling hook: project root

HEADER = "Approve plan"  # the question tool caps a header at 12 characters
STORE = os.path.join(".sdlc", ".work", "approvals.json")
TYPED = re.compile(r"approve(?:\s+([A-Za-z0-9][\w./-]*?))?[.!]?", re.I)


def key(store, repo, feature):
    """The name `feature` (whose state is in `repo`) is approved under in the store at `store`: its bare name for the
    store's own repo (3.16 records and typed `approve <name>` keep working), `<nested path>/<name>` for a repo nested
    inside it, so namesakes in the two repos never share one approval."""
    try:
        rel = os.path.relpath(os.path.realpath(repo), os.path.realpath(store))
    except ValueError:  # another drive
        return feature
    if rel == "." or rel == ".." or rel.startswith(".." + os.sep) or os.path.isabs(rel):
        return feature  # the store's own repo, or one outside it (as before): the bare name
    return rel.replace(os.sep, "/") + "/" + feature  # a folder named `..n` inside the repo is nested too


SKIP = {".git", ".sdlc", "node_modules", "vendor", ".venv", "venv", "__pycache__", "dist", "build", "target"}


def nested_repos(project):
    """Repos one or two folders inside `project` that hold `.sdlc` and `.git` (a nested repo, a workbench's app repo).
    A folder link is never entered, so no state file outside the project is read through one, and the folders that
    hold dependencies or build output are never listed (this runs on every prompt)."""
    found = []

    def folders(d):
        try:
            names = sorted(os.listdir(d))
        except OSError:
            return []
        return [os.path.join(d, n) for n in names if n not in SKIP and not n.startswith(".")  # .claude/worktrees: its own
                and not os.path.islink(os.path.join(d, n))
                and os.path.isdir(os.path.join(d, n))]
    for first in folders(project):
        for repo in [first] + folders(first):
            if os.path.isdir(os.path.join(repo, ".sdlc")) and not os.path.islink(os.path.join(repo, ".sdlc")) \
                    and os.path.lexists(os.path.join(repo, ".git")):
                found.append(repo)
    return found


def load(root):
    return sdlc_scopes.read_record(root, STORE)


BY = ("dialog", "typed")


def approved(root, feature):
    """How the user approved `feature`'s plan (`dialog` or `typed`), or None. The store is read like input: any
    other value counts as no approval."""
    entry = load(root).get(feature)
    by = entry.get("by") if isinstance(entry, dict) else None
    return by if by in BY else None


def forget(root, feature):
    """Drop `feature`'s approval: the plan it covered changed, or the move to Build used it. No write when there is
    none (every prompt calls it for each waiting feature). False when there was one and it couldn't be dropped."""
    data = load(root)
    if data.pop(feature, None) is not None:
        return sdlc_scopes.write_record(root, STORE, data)
    return True


def _read(root):
    """The store's entries; None when there is no store; raises when one is there but can't be read as an object."""
    if not os.path.lexists(os.path.join(root, STORE)):
        return None
    data = sdlc_scopes.read_repo_json(root, STORE)
    if not isinstance(data, dict):
        raise ValueError(f"{STORE} isn't a JSON object")
    return data


def started(root, feature):
    """`state.py new` created `feature`: an approval left under its name by a feature deleted by hand never carries
    over, whatever the policy (this hook records approvals under any). False when that can't be made sure: a store
    there that can't be read (left as it is: it holds other features' approvals) or written."""
    try:
        data = _read(root)
    except Exception:
        return False
    if data is None or feature not in data:
        return True
    data.pop(feature)
    return sdlc_scopes.write_record(root, STORE, data)


def waiting(root):
    """Active features still at Define (Stage 1)."""
    return [name for name, _ in sdlc_layout.active_at(root, sdlc_layout.DEFINE)]


def record(root, feature, by):
    data = load(root)
    data[feature] = {"by": by, "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    sdlc_scopes.write_record(root, STORE, data)


def main():
    data = json.load(sys.stdin)
    event = data.get("hook_event_name")
    project = vf.project_root(data.get("cwd"))  # where user_answer.py records the questions asked
    root = (sdlc_scopes.gate_root(project) or project) if project else project  # the store state.py reads
    if not root or event not in ("PostToolUse", "UserPromptSubmit") or sdlc_scopes.advisory_from(root):
        return
    names = sorted({key(root, repo, name) for repo in dict.fromkeys([root, project, *nested_repos(project)])
                    for name in waiting(repo)})
    if not names:
        return
    if event == "PostToolUse":
        answer = user_answer.answered(project, data, HEADER)
        if not answer:
            return
        asked = " ".join(str(q.get("question") or "") for q in (data.get("tool_input") or {}).get("questions") or []
                         if isinstance(q, dict) and (q.get("header") or "").strip().lower() == HEADER.lower())
        # a nested key counts wherever it stands as a whole name, inside a longer path too (`N/x/state.md`); a bare
        # name counts inside a path as well, but never when a nested namesake's key is in the question
        within = lambda n: re.search(rf"(?<![\w.-]){re.escape(n)}(?![\w.-])", asked)  # noqa: E731
        nested = [n for n in names if "/" in n and within(n)]
        plain = re.findall(r"[A-Za-z0-9][\w.-]*[A-Za-z0-9]|[A-Za-z0-9]", asked)
        named = nested + [n for n in names if "/" not in n and n in plain
                          and not any(k.endswith("/" + n) for k in nested)]
        if len(named) != 1:  # the question must name the one waiting feature it asks about
            return
        if re.sub(r"\s*\(recommended\)\s*$", "", answer, flags=re.I).strip().lower() != "approve":
            forget(root, named[0])  # `Change something` or any other answer: the plan shown isn't approved
            return
        chosen, by = named, "dialog"
    else:
        m = TYPED.fullmatch((data.get("prompt") or "").strip())
        if not m:
            for name in names:
                forget(root, name)
            return
        named = [n for n in names if n == m.group(1)] or [n for n in names if m.group(1) and n.lower() == m.group(1).lower()]
        named = named if len(named) == 1 else []  # two names differing only in case: say which exactly
        chosen = named if m.group(1) else names if len(names) == 1 else []
        by = "typed"
    for name in chosen:
        record(root, name, by)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        main()
    except Exception:
        pass
    sys.exit(0)
