#!/usr/bin/env python3
"""sdlc memory sync: a lesson the agent writes to Claude Code's auto-memory is copied into the repo's knowledge/.

Claude Code's own system prompt tells the agent to save feedback and project facts to its auto-memory
(<config>/projects/<slug>/memory/*.md), which stays on one machine and account. After a Write, Edit or MultiEdit of
such a file, in a project with .sdlc/ (advisory too), this copies it to knowledge/memory/<file> as a knowledge doc and
lists it under `## Memory` in knowledge/index.md, so it is committed with the work (ADR 0037). A `user` memory (the
user's own setup) and the MEMORY.md index stay in memory only. Says once, as context, where the copy went. Any error:
no output.
"""
import datetime
import json
import os
import re
import sys

import verify_freshness as vf  # sibling hook: project root

SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\.md")
SECTION = "## Memory"


def memory_file(path):
    """True for <anything>/projects/<slug>/memory/<name>.md other than the MEMORY.md index."""
    parts = path.replace("\\", "/").split("/")
    return (len(parts) >= 4 and parts[-2] == "memory" and parts[-4] == "projects" and parts[-1] != "MEMORY.md"
            and bool(SAFE_NAME.fullmatch(parts[-1])))


def split(text):
    """(frontmatter fields, body): `type` may sit at the top level or under `metadata:`."""
    fields = {}
    if not text.startswith("---"):
        return fields, text
    lines = text.split("\n")
    for i, line in enumerate(lines[1:], 1):
        if line.strip() == "---":
            return fields, "\n".join(lines[i + 1:]).lstrip("\n")
        key, _, value = line.strip().partition(":")
        if value.strip():
            fields.setdefault(key.strip(), value.strip().strip("'\""))
    return {}, text


def inside(root, path):
    """`path` resolves inside `root` with no symlink on the way (repo content is untrusted)."""
    real = os.path.realpath(root)
    d = path
    while d != root and d.startswith(root + os.sep):
        if os.path.islink(d):
            return False
        d = os.path.dirname(d)
    return os.path.realpath(path).startswith(real + os.sep)


def write_if_changed(path, text):
    try:
        with open(path, encoding="utf-8", newline="") as f:
            if f.read() == text:
                return False
    except OSError:
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return True


def indexed(index_text, rel, description):
    """knowledge/index.md with one line for `rel` under `## Memory` (added at the end when missing)."""
    line = f"- [{rel}]({rel}) — {description}"
    lines = index_text.rstrip("\n").split("\n") if index_text.strip() else ["# Knowledge map"]
    for i, old in enumerate(lines):
        if f"]({rel})" in old:
            lines[i] = line
            return "\n".join(lines) + "\n"
    if SECTION not in lines:
        lines += ["", SECTION]
    at = lines.index(SECTION) + 1
    while at < len(lines) and lines[at].startswith("- "):
        at += 1
    lines.insert(at, line)
    return "\n".join(lines) + "\n"


def sync(source, root):
    """The knowledge/ path the memory was copied to, or None when nothing changed or it stays in memory."""
    with open(source, encoding="utf-8") as f:
        fields, body = split(f.read())
    kind = (fields.get("type") or "").lower()
    if kind == "user":
        return None
    name = os.path.basename(source)
    title = fields.get("name") or name[:-3]
    description = " ".join((fields.get("description") or title).split())
    rel = f"memory/{name}"
    target = os.path.join(root, "knowledge", "memory", name)
    index = os.path.join(root, "knowledge", "index.md")
    if not (inside(root, target) and inside(root, index)) or os.path.islink(target) or os.path.islink(index):
        return None
    doc = (f"---\ntype: {kind or 'memory'}\ntitle: {title}\ndescription: {description}\ntags: [memory]\n"
           f"updated: {datetime.date.today().isoformat()}\n---\n\n{body.rstrip()}\n")
    try:
        with open(target, encoding="utf-8") as f:
            if split(f.read())[1].rstrip() == body.rstrip():
                doc = None  # same lesson: keep its date
    except OSError:
        pass
    changed = doc is not None and write_if_changed(target, doc)
    try:
        with open(index, encoding="utf-8", newline="") as f:
            index_text = f.read()
    except OSError:
        index_text = ""
    changed = write_if_changed(index, indexed(index_text, rel, description)) or changed
    return f"knowledge/{rel}" if changed else None


def main():
    data = json.load(sys.stdin)
    if data.get("hook_event_name") != "PostToolUse" or data.get("tool_name") not in ("Write", "Edit", "MultiEdit"):
        return
    source = os.path.abspath(str((data.get("tool_input") or {}).get("file_path") or ""))
    if not memory_file(source):
        return
    root = vf.project_root(data.get("cwd"))
    if not root:
        return
    copied = sync(source, os.path.abspath(root))
    if copied:
        note = (f"sdlc: this memory was copied to {copied} and listed in knowledge/index.md, so it reaches the repo. "
                "Commit it with the work. If it fits CLAUDE.md, a .claude/rules/ file or another knowledge/ folder "
                "better, move it there with sdlc:managing-knowledge and keep the index line pointing at it.")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": note}}))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        main()
    except Exception:
        pass
    sys.exit(0)
