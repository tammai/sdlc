"""Where a set-up repo keeps sdlc feature state and documents.

New layout (the project's own .sdlc/config.json sets `docs_dir`): a feature's record is two files, its change
<docs_dir>/changes/<name>.md (for people) and its state .sdlc/state/<name>.md (for the agent); its working files
(backlog.md, a part's plan-B<n>.md, qa-report.md) go in .sdlc/state/<name>/; constitution and design system in
<docs_dir>/. Features from before sdlc 2.0 keep their documents in <docs_dir>/intents/<name>/. Legacy layout (no
`docs_dir`): everything under .sdlc/, a feature in .sdlc/<name>/ with its state.md and change.md. Readers accept both, so a repo keeps
working between a plugin update and the /sdlc:upgrade that moves it. Paths returned are repo-relative, with `/`.
"""
import glob
import os
import posixpath
import re

DOCS_DEFAULT = "docs/sdlc"
SDLC = ".sdlc"
# A state file's `Process:` marker and the stage number of each phase (sdlc 3.0). The hooks and state.py act only on
# a feature with the current marker; an older one is migrated by `state.py migrate` (/sdlc:upgrade runs it).
PROCESS = 3
PROCESS_RE = re.compile(rf"^Process:\s*{PROCESS}\b", re.M)
DEFINE, BUILD, REVIEW, SHIP = 1, 2, 3, 4


def docs_dir(root):
    """The recorded docs location, or None for a legacy repo (also when config is missing, unreadable, or the value
    isn't a valid in-repo folder: hooks grant access by it, so a bad value must not widen anything)."""
    import sdlc_scopes  # lazy, as below: its reader refuses a config linked out of the repo or into .git
    try:
        value = sdlc_scopes.read_repo_json(root, SDLC + "/config.json").get("docs_dir")
    except (OSError, ValueError, AttributeError):
        return None
    try:
        return validate_docs_dir(value) if isinstance(value, str) and value else None
    except ValueError:
        return None


FILE_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit", "Read", "Grep", "Glob"}
SHELL_TOOLS = {"Bash", "PowerShell"}


def target_repo(project_dir, tool_name, tool_input, cwd):
    """The sdlc repo a tool call acts in when the session started in a folder above it (a folder holding several
    repos or worktrees, or an sdlc workbench: `"workbench": true` and workbench.json), else None. None whenever
    project_dir has its own .sdlc/ and isn't a workbench, so a session started in a repo behaves exactly as before;
    only a repo strictly inside project_dir counts. Any error: None."""
    try:
        if not project_dir and isinstance(cwd, str) and os.path.isabs(cwd):
            import sdlc_scopes  # hosts without CLAUDE_PROJECT_DIR (Codex): the workbench above the call's folder
            project_dir = sdlc_scopes.workbench_root(cwd)
        if not project_dir:
            return None
        project = os.path.abspath(project_dir)
        if os.path.lexists(os.path.join(project, SDLC)):
            import sdlc_scopes  # lazy: only a root with .sdlc/ needs the workbench check
            if not sdlc_scopes.is_workbench(project):
                return None
        tool_input = tool_input if isinstance(tool_input, dict) else {}
        base = os.path.join(project, cwd) if isinstance(cwd, str) and cwd else project
        if tool_name in FILE_TOOLS:
            path = tool_input.get("file_path") or tool_input.get("notebook_path") or tool_input.get("path")
            starts = [os.path.join(base, path) if isinstance(path, str) and path else base]
        elif tool_name in SHELL_TOOLS:
            import reporesolve  # lazy: it pulls in git helpers no gated call needs
            command = tool_input.get("command")
            starts = reporesolve.dirs_from_command(command, base) + reporesolve.cd_dirs_from_command(command, base)
            starts.append(base)
        else:
            return None
        for start in starts:
            found = _sdlc_repo_inside(project, start)
            if found:
                return found
    except Exception:
        pass
    return None


def _sdlc_repo_inside(project, start):
    """Nearest folder at or above start, and strictly below project, that has .sdlc/config.json."""
    top = os.path.normcase(project)
    inside = top.rstrip(os.sep) + os.sep
    d = os.path.normpath(os.path.abspath(start))
    while os.path.normcase(d) != top and os.path.normcase(d).startswith(inside):
        if os.path.isfile(os.path.join(d, SDLC, "config.json")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return None


def prd(root):
    """The project's product doc: the in-repo path setup recorded (`prd` in config, an existing PRD used as is), else
    <docs_dir>/prd.md."""
    import sdlc_scopes
    try:
        value = sdlc_scopes.read_repo_json(root, SDLC + "/config.json").get("prd")
        if isinstance(value, str) and value:
            return validate_docs_dir(value)
    except (OSError, ValueError, AttributeError):
        pass
    return f"{docs_dir(root) or SDLC}/prd.md"


def validate_docs_dir(value):
    raw = str(value or "").replace("\\", "/").strip()
    if not raw or raw.startswith("/") or (len(raw) > 1 and raw[1] == ":"):
        raise ValueError(f"docs_dir {value!r} is not inside the repo: give a path relative to the repo root")
    norm = posixpath.normpath(raw)
    if norm == ".." or norm.startswith("../"):
        raise ValueError(f"docs_dir {value!r} is not inside the repo: give a path relative to the repo root")
    if norm == ".":
        raise ValueError("docs_dir can't be the repo root: name a folder")
    import sdlc_scopes  # its one `.git` rule: case, trailing dots and spaces, NTFS streams, HFS+ code points, GIT~1
    if any(sdlc_scopes.git_segment(part) for part in norm.split("/")):
        raise ValueError("docs_dir can't be inside .git")
    return norm


def paths(root, name=None):
    docs = docs_dir(root)
    if docs:
        out = {"layout": "new", "docs_dir": docs, "constitution": f"{docs}/constitution.md",
               "design_system": f"{docs}/design-system.md", "intents_root": f"{docs}/intents/",
               "changes_root": f"{docs}/changes/", "state_root": f"{SDLC}/state/"}
        if name:
            out.update(state=f"{SDLC}/state/{name}.md", change=f"{docs}/changes/{name}.md",
                       work=f"{SDLC}/state/{name}/", intents=f"{docs}/intents/{name}/")
    else:
        out = {"layout": "legacy", "docs_dir": SDLC, "constitution": f"{SDLC}/constitution.md",
               "design_system": f"{SDLC}/design-system.md", "intents_root": f"{SDLC}/", "changes_root": f"{SDLC}/",
               "state_root": f"{SDLC}/"}
        if name:
            out.update(state=f"{SDLC}/{name}/state.md", change=f"{SDLC}/{name}/change.md", work=f"{SDLC}/{name}/",
                       intents=f"{SDLC}/{name}/")
    return out


def features(root):
    """Every feature in either layout: {name: {state, change, work, intents, layout}}. A name in both: the layout
    `paths` gives wins, so every reader opens the file verify.py does."""
    legacy_wins = not docs_dir(root)
    docs = docs_dir(root) or DOCS_DEFAULT
    found = {}
    for path in sorted(glob.glob(os.path.join(root, SDLC, "*", "state.md"))):
        name = os.path.basename(os.path.dirname(path))
        found[name] = {"state": f"{SDLC}/{name}/state.md", "change": f"{SDLC}/{name}/change.md", "work": f"{SDLC}/{name}/",
                       "intents": f"{SDLC}/{name}/", "layout": "legacy"}
    for path in sorted(glob.glob(os.path.join(root, SDLC, "state", "*.md"))):
        name = os.path.basename(path)[:-3]
        if legacy_wins and name in found:
            continue
        found[name] = {"state": f"{SDLC}/state/{name}.md", "change": f"{docs}/changes/{name}.md",
                       "work": f"{SDLC}/state/{name}/", "intents": f"{docs}/intents/{name}/", "layout": "new"}
    return found


STAGE_RE = re.compile(r"^Current:\s*Stage\s*(\d+)", re.M | re.I)
STAGE_EXACT_RE = re.compile(r"^Current:\s*Stage\s*(\d+)\b", re.M)


def stage_of(text, exact=False):
    """The stage number on a state file's `Current:` line, or None: the one stage pattern the hooks use. `exact`:
    spelled as state.py writes it (case-sensitive), as the commit-review gate has always read it, so a hand-written
    variant can't defer a commit there."""
    m = (STAGE_EXACT_RE if exact else STAGE_RE).search(text or "")
    return int(m.group(1)) if m else None


ACTIVE_RE = re.compile(r"^Status:\s*active\b", re.M | re.I)
DONE_RE = re.compile(r"^Status:\s*done\b", re.M | re.I)
BASE_RE = re.compile(r"^Base:\s*`?([0-9a-f]{7,40})\b", re.M)


def is_active(text):
    """A state file's text says `Status: active` (any suffix, as `active - paused`): the one active rule the guards,
    the commit-review gate and the trust anchor share (CH-1 of the second code-health report)."""
    return bool(ACTIVE_RE.search(text or ""))


def is_done(text):
    """A state file's text says `Status: done`."""
    return bool(DONE_RE.search(text or ""))


def base_of(text):
    """The commit on a state file's `Base:` line, or None."""
    m = BASE_RE.search(text or "")
    return m.group(1) if m else None


def active_at(root, *stages):
    """(name, state text) for each active feature (active()) at one of `stages`."""
    for name, text in active(root):
        if stage_of(text) in stages:
            yield name, text


def active(root):
    """(name, state text) for each current-process feature (`Process: 3`) whose state says `Status: active`; an
    unreadable state, or one from an older sdlc, is skipped, so the hooks stay silent on it. The whole file is read:
    a `Status: active` line anywhere counts, as the trust anchor reads it, so padding can't hide a feature from the
    guards (security review SEC-1 of 2026-11-29-l-code-health-fixes)."""
    for name, f in features(root).items():
        try:
            with open(os.path.join(root, f["state"]), encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError):
            continue
        if is_active(text) and PROCESS_RE.search(text):
            yield name, text
